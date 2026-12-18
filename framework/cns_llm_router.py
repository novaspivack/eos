"""Unified Optional Per-Task Model Router, OpenRouter Support & Hard FinOps Caps for EOS.

Pure Python 3.10+ standard library + sibling EOS modules (zero external runtime
dependencies). Defaults to ``$0`` built-in deterministic mode (``local``) and is
strictly decoupled from the ``v1.10.0`` Companion Node (``companion_node`` is
reserved).

Security & FinOps invariants:
- Zero-leak secrets: configs persist ONLY environment variable names
  (``OPENROUTER_API_KEY``, etc.) in ``0o600`` gitignored ``.eos-local/models.json``
  (primary repo root, strictly non-nested ``.eos-local/models.lock``) and never echo
  raw secret values.
- SSRF defense-in-depth: loopback-only HTTP (``127.0.0.1``/``localhost``/``::1``,
  proxy bypass, redirects disabled) for Ollama/LM Studio; HTTPS-only + private/
  metadata IP/DNS blocking + ``_NoRedirectHandler`` on POST + ``4 MiB`` response cap
  for remote endpoints.
- Pure 256-state ``evaluate_model_routing_budget_gate()`` (8 booleans -> Lean 4 ``#59``)
  enforces untrusted card denial, ``MAX_TOKENS`` fail-loud, OpenRouter-aware
  cross-model verifier family enforcement on every hop, anti-escalation cost guard,
  and hard USD/token caps with ``$0`` downgrade + deduplicated Owner Inbox alerting.
"""

from __future__ import annotations

import contextlib
import copy
import dataclasses
from dataclasses import dataclass, field
import hmac
import http.server
import inspect
import ipaddress
import json
import math
import os
from pathlib import Path
import re
import secrets
import socket
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Iterator, Mapping, Sequence

try:
    import fcntl as _fcntl
except ImportError:  # pragma: no cover - non-POSIX fallback
    _fcntl = None  # type: ignore[assignment]

try:
    from _atomic import atomic_write_text
except ImportError:  # pragma: no cover - package-relative fallback
    from ._atomic import atomic_write_text

try:
    import cns_secret_patterns
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_secret_patterns  # type: ignore[no-redef]

try:
    import cns_security
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_security  # type: ignore[no-redef]

try:
    from cns_version import CNS_VERSION
except ImportError:  # pragma: no cover - package-relative fallback
    try:
        from .cns_version import CNS_VERSION
    except ImportError:
        CNS_VERSION = "0.0.0-unknown"


# ---------------------------------------------------------------------------
# Constants, Surfaces, Cost Tiers & Provider Catalog (12 Presets)
# ---------------------------------------------------------------------------

TASK_SURFACES: tuple[str, ...] = (
    "dashboard_chat",
    "email_cos",
    "inbox_triage",
    "autopilot_reflex",
    "headless_worker",
    "cross_model_verifier",
    "summarizer_and_digest",
)
RESERVED_TASK_SURFACES: tuple[str, ...] = ("companion_node",)
ALL_TASK_SURFACES: tuple[str, ...] = (*TASK_SURFACES, *RESERVED_TASK_SURFACES)

COST_TIERS: tuple[str, ...] = ("zero", "low", "standard", "frontier")
COST_TIER_RANK: dict[str, int] = {tier: idx for idx, tier in enumerate(COST_TIERS)}

MAX_FALLBACK_HOPS = 5
MAX_RESPONSE_BYTES = 4 * 1024 * 1024  # 4 MiB hard response cap
CIRCUIT_BREAKER_THRESHOLD = 3
CIRCUIT_BREAKER_COOLDOWNS: tuple[int, ...] = (60, 180, 600)
DEFAULT_TIMEOUT_SECONDS = 60
DEFAULT_MAX_TOKENS_PER_CALL = 16384

SAFE_ENV_VAR_RE = re.compile(r"^[A-Z][A-Z0-9_]{0,63}$")
SAFE_PROFILE_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
LOOPBACK_HOSTS: frozenset[str] = frozenset({"127.0.0.1", "localhost", "::1"})

_REASONING_MODEL_RE = re.compile(r"^(?:o[134](?:$|[-._])|gpt-[56](?:$|[-._]))")
_GEMINI_THINKING_MODEL_RE = re.compile(r"(?:gemini-2\.5|gemini-3|thinking)")
_FRONTIER_MODEL_RE = re.compile(
    r"(?:^|[-._/:])(?:opus|gpt-5(?:\.\d+)?|gpt-6(?:\.\d+)?|o1|o3|o4|gemini-2\.5-pro|gemini-3(?:\.\d+)?-pro|mistral-large|grok-3|grok-4)(?:$|[-._/:])"
)
_LOW_COST_MODEL_RE = re.compile(
    r"(?:(?:^|[-._/:])(?:mini|flash|haiku|nano|small|lite)(?:$|[-._/:])|(?:^|[-._/:])(?:deepseek|groq|llama|qwen)|(?:^|[-._/:])(?:8b|7b|14b)(?:$|[-._/:]))"
)

_BLOCKED_HOSTNAMES: frozenset[str] = frozenset(
    {
        "localhost",
        "localhost.localdomain",
        "ip6-localhost",
        "ip6-loopback",
        "metadata",
        "metadata.google.internal",
        "metadata.goog",
        "instance-data",
    }
)
_CGNAT_NET = ipaddress.ip_network("100.64.0.0/10")
_METADATA_V4_NET = ipaddress.ip_network("169.254.0.0/16")

PROVIDER_CATALOG: list[dict[str, Any]] = [
    {
        "id": "local",
        "label": "Built-In Commands Only ($0, No AI)",
        "kind": "local",
        "cost_tier": "zero",
        "default_base_url": "",
        "default_model": "eos-local",
        "default_api_key_env": "",
        "requires_key": False,
        "local_detect": False,
        "supports_reasoning": False,
        "supports_streaming": False,
        "notes": "Zero API keys, zero AI inference: explicit /commands and structured repo lookup only. Choose Ollama/LM Studio ($0 local LLM) or a cloud provider for natural-language reasoning and prose drafting.",
    },
    {
        "id": "ollama",
        "label": "Ollama (Local Models, $0)",
        "kind": "openai_compat",
        "cost_tier": "zero",
        "default_base_url": "http://127.0.0.1:11434/v1",
        "default_model": "qwen2.5:14b",
        "default_api_key_env": "",
        "requires_key": False,
        "local_detect": True,
        "supports_reasoning": True,
        "supports_streaming": True,
        "notes": "Connects to local Ollama OpenAI-compatible server on 127.0.0.1:11434.",
    },
    {
        "id": "lmstudio",
        "label": "LM Studio (Local Models, $0)",
        "kind": "openai_compat",
        "cost_tier": "zero",
        "default_base_url": "http://127.0.0.1:1234/v1",
        "default_model": "local-model",
        "default_api_key_env": "",
        "requires_key": False,
        "local_detect": True,
        "supports_reasoning": True,
        "supports_streaming": True,
        "notes": "Connects to local LM Studio OpenAI-compatible server on 127.0.0.1:1234.",
    },
    {
        "id": "openrouter",
        "label": "OpenRouter (Any Model)",
        "kind": "openai_compat",
        "cost_tier": "standard",
        "default_base_url": "https://openrouter.ai/api/v1",
        "default_model": "openai/gpt-4.1-mini",
        "default_api_key_env": "OPENROUTER_API_KEY",
        "requires_key": True,
        "local_detect": False,
        "supports_reasoning": True,
        "supports_streaming": True,
        "notes": "Route to any OpenRouter model slug (e.g. anthropic/claude-sonnet-4, google/gemini-2.5-flash, openai/gpt-4.1-mini).",
    },
    {
        "id": "openai",
        "label": "OpenAI",
        "kind": "openai_compat",
        "cost_tier": "standard",
        "default_base_url": "https://api.openai.com/v1",
        "default_model": "gpt-4.1-mini",
        "default_api_key_env": "OPENAI_API_KEY",
        "requires_key": True,
        "local_detect": False,
        "supports_reasoning": True,
        "supports_streaming": True,
        "notes": "Standard OpenAI Chat Completions API.",
    },
    {
        "id": "anthropic",
        "label": "Anthropic Claude",
        "kind": "anthropic",
        "cost_tier": "standard",
        "default_base_url": "https://api.anthropic.com/v1",
        "default_model": "claude-sonnet-4-20250514",
        "default_api_key_env": "ANTHROPIC_API_KEY",
        "requires_key": True,
        "local_detect": False,
        "supports_reasoning": True,
        "supports_streaming": True,
        "notes": "Anthropic Messages API.",
    },
    {
        "id": "gemini",
        "label": "Google Gemini API",
        "kind": "gemini",
        "cost_tier": "standard",
        "default_base_url": "https://generativelanguage.googleapis.com/v1beta",
        "default_model": "gemini-2.5-flash",
        "default_api_key_env": "GEMINI_API_KEY",
        "requires_key": True,
        "local_detect": False,
        "supports_reasoning": True,
        "supports_streaming": True,
        "notes": "Google Gemini REST API (Paid Tier recommended).",
    },
    {
        "id": "deepseek",
        "label": "DeepSeek",
        "kind": "openai_compat",
        "cost_tier": "low",
        "default_base_url": "https://api.deepseek.com/v1",
        "default_model": "deepseek-chat",
        "default_api_key_env": "DEEPSEEK_API_KEY",
        "requires_key": True,
        "local_detect": False,
        "supports_reasoning": True,
        "supports_streaming": True,
        "notes": "DeepSeek OpenAI-compatible API (deepseek-chat, deepseek-reasoner).",
    },
    {
        "id": "xai",
        "label": "xAI / Grok",
        "kind": "openai_compat",
        "cost_tier": "standard",
        "default_base_url": "https://api.x.ai/v1",
        "default_model": "grok-3-mini",
        "default_api_key_env": "XAI_API_KEY",
        "requires_key": True,
        "local_detect": False,
        "supports_reasoning": True,
        "supports_streaming": True,
        "notes": "xAI Grok OpenAI-compatible API (grok-3-mini, grok-3).",
    },
    {
        "id": "groq",
        "label": "Groq",
        "kind": "openai_compat",
        "cost_tier": "low",
        "default_base_url": "https://api.groq.com/openai/v1",
        "default_model": "llama-3.3-70b-versatile",
        "default_api_key_env": "GROQ_API_KEY",
        "requires_key": True,
        "local_detect": False,
        "supports_reasoning": True,
        "supports_streaming": True,
        "notes": "Groq fast inference OpenAI-compatible API (llama-3.3-70b-versatile).",
    },
    {
        "id": "mistral",
        "label": "Mistral",
        "kind": "openai_compat",
        "cost_tier": "low",
        "default_base_url": "https://api.mistral.ai/v1",
        "default_model": "mistral-small-latest",
        "default_api_key_env": "MISTRAL_API_KEY",
        "requires_key": True,
        "local_detect": False,
        "supports_reasoning": True,
        "supports_streaming": True,
        "notes": "Mistral AI OpenAI-compatible API (mistral-small-latest, mistral-large-latest).",
    },
    {
        "id": "openai_compat",
        "label": "Custom OpenAI-Compatible",
        "kind": "openai_compat",
        "cost_tier": "zero",
        "default_base_url": "http://127.0.0.1:8000/v1",
        "default_model": "custom-model",
        "default_api_key_env": "CNS_CUSTOM_API_KEY",
        "requires_key": False,
        "local_detect": True,
        "supports_reasoning": True,
        "supports_streaming": True,
        "notes": "Any vLLM, LiteLLM, Together, Fireworks, or self-hosted /v1/chat/completions server.",
    },
]

PROVIDER_MAP: dict[str, dict[str, Any]] = {p["id"]: p for p in PROVIDER_CATALOG}

_OFFICIAL_PROVIDER_HOSTS: frozenset[str] = frozenset(
    {
        (urllib.parse.urlsplit(p["default_base_url"]).hostname or "").lower()
        for p in PROVIDER_CATALOG
        if str(p.get("default_base_url") or "").startswith("https://")
    }
    - {""}
)

DEFAULT_SETTINGS: dict[str, Any] = {
    "provider": "local",
    "model": "eos-local",
    "base_url": "",
    "api_key_env": "",
    "context_budget_tokens": 16000,
    "auto_rollover_ratio": 0.80,
    "local_slash_fast_path": True,
}

MODEL_ROUTING_BUDGET_GATE_DECISIONS: tuple[str, ...] = (
    "deny_untrusted_card_override",
    "fail_truncated_max_tokens",
    "deny_verifier_same_family",
    "deny_unapproved_fallback_escalation",
    "downgrade_zero_cost_unconfigured",
    "downgrade_zero_cost_cap_breach",
    "deny_circuit_open",
    "allow_zero_cost_call",
    "allow_paid_call",
)

_ORIG_URLOPEN = urllib.request.urlopen
_ORIG_BUILD_OPENER = urllib.request.build_opener


# ---------------------------------------------------------------------------
# Exceptions & Result Type
# ---------------------------------------------------------------------------


class LlmRouterError(RuntimeError):
    """Base error for EOS unified LLM routing & SSRF/config validation."""

    def __init__(self, message: str, *, code: str = "llm_router_error") -> None:
        super().__init__(message)
        self.code = code


class LlmRouterConfigError(LlmRouterError, ValueError):
    """Raised when ``models.json`` or profile arguments violate security/schema rules."""


class LlmRouterSSRFError(LlmRouterError, PermissionError):
    """Raised when an outbound LLM endpoint URL violates SSRF or redirect policy."""


@dataclass
class LlmResult:
    """Structured result returned by :func:`route_llm_call`."""

    ok: bool
    text: str = ""
    status: str = "ok"
    error: str = ""
    provider: str = "local"
    model: str = "eos-local"
    profile: str = "local_default"
    model_family: str = "unknown"
    cost_tier: str = "zero"
    surface: str = "dashboard_chat"
    gate_decision: str = "allow_zero_cost_call"
    truncated: bool = False
    downgraded_to_zero_cost: bool = False
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    total_tokens: int = 0
    cost_usd: float = 0.0
    cost_source: str = "explicit"
    latency_ms: int = 0
    hops_attempted: list[dict[str, Any]] = field(default_factory=list)
    usage_recorded: bool = False


# ---------------------------------------------------------------------------
# Pure 256-State Formal Decision Gate (Lean 4 #59 Ready)
# ---------------------------------------------------------------------------


def evaluate_model_routing_budget_gate(
    provider_configured: bool,
    is_paid_provider: bool,
    within_budget_caps: bool,
    card_override_allowed: bool,
    verifier_family_ok: bool,
    fallback_tier_allowed: bool,
    circuit_breaker_closed: bool,
    not_truncated_max_tokens: bool,
) -> str:
    """Evaluate the 256-state (8-boolean) model routing, budget, and safety gate.

    Finite domain (256 states): 8 boolean predicates.
    Invariants proved by ``ModelRoutingBudgetGateMatrix.lean``:
    - ``unconfigured_never_spends``: ``not provider_configured`` never returns ``allow_paid_call``.
    - ``cap_breach_downgrades_to_zero_cost``: paid call with ``not within_budget_caps`` downgrades
      to ``downgrade_zero_cost_cap_breach`` (never ``allow_paid_call``).
    - ``verifier_same_family_denied``: ``not verifier_family_ok`` never allows a call.
    - ``unapproved_fallback_escalation_denied``: ``not fallback_tier_allowed`` never allows a call.
    - ``max_tokens_never_silent_success``: ``not not_truncated_max_tokens`` never allows a call.
    - ``untrusted_card_override_denied``: ``not card_override_allowed`` returns
      ``deny_untrusted_card_override``.
    - ``allow_paid_call_iff``: ``allow_paid_call`` iff all 8 predicates are True.
    """
    if not bool(card_override_allowed):
        return "deny_untrusted_card_override"
    if not bool(not_truncated_max_tokens):
        return "fail_truncated_max_tokens"
    if not bool(verifier_family_ok):
        return "deny_verifier_same_family"
    if not bool(fallback_tier_allowed):
        return "deny_unapproved_fallback_escalation"
    if not bool(provider_configured):
        return "downgrade_zero_cost_unconfigured"
    if bool(is_paid_provider) and not bool(within_budget_caps):
        return "downgrade_zero_cost_cap_breach"
    if not bool(circuit_breaker_closed):
        return "deny_circuit_open"
    if bool(is_paid_provider):
        return "allow_paid_call"
    return "allow_zero_cost_call"


# ---------------------------------------------------------------------------
# Unified OpenRouter-Aware Model Family & Cost Tier Helpers
# ---------------------------------------------------------------------------


_OPENROUTER_AUTO_SLUGS: frozenset[str] = frozenset(
    {
        "openrouter",
        "openrouter/auto",
        "openrouter:openrouter/auto",
        "openrouter/free",
        "openrouter:openrouter/free",
        "openrouter/horizon-alpha",
        "openrouter:openrouter/horizon-alpha",
        "auto",
    }
)
_OPENROUTER_MODIFIERS: frozenset[str] = frozenset(
    {"free", "beta", "nitro", "floor", "online", "extended", "exacto", "thinking"}
)
_CANONICAL_FAMILIES: frozenset[str] = frozenset(
    {"anthropic_claude", "google_gemini", "openai", "xai_grok", "open_weights"}
)


def resolve_model_family(
    raw_model_or_tool: Any,
    *,
    provider: str = "",
    include_devin: bool = False,
) -> str:
    """Resolve a raw model, OpenRouter slug, or tool name to a canonical family.

    OpenRouter slugs (e.g. ``openrouter:anthropic/claude-sonnet-4``,
    ``openrouter/openai/gpt-4.1-mini:free``) resolve to the underlying vendor
    family. Dynamic meta-routers (``openrouter/auto``, ``openrouter/free``)
    fail closed as ``"unknown"`` so cross-model verification cannot be bypassed.
    """
    clean = str(raw_model_or_tool or "").strip().lower()
    clean_prov = str(provider or "").strip().lower()
    if not clean:
        if clean_prov and clean_prov not in ("openrouter", "local", "openai_compat"):
            clean = clean_prov
        else:
            return "unknown"

    if clean in _CANONICAL_FAMILIES or (include_devin and clean == "devin"):
        return clean

    if clean in _OPENROUTER_AUTO_SLUGS:
        return "unknown"

    # Strip leading openrouter: / openrouter/ router prefix to inspect underlying vendor slug
    work = clean
    if work.startswith("openrouter:"):
        work = work[len("openrouter:") :].strip()
    elif work.startswith("openrouter/"):
        work = work[len("openrouter/") :].strip()
    if not work or work in _OPENROUTER_AUTO_SLUGS or work.startswith("openrouter/"):
        return "unknown"

    # Strip trailing OpenRouter routing modifiers (:free, :nitro, etc.)
    if ":" in work:
        head, tail = work.rsplit(":", 1)
        if tail in _OPENROUTER_MODIFIERS:
            work = head

    # Normalize vendor alias "x-ai" -> "xai" before tokenization
    work = work.replace("x-ai/", "xai/").replace("x-ai:", "xai:")

    tokens = [tok for tok in re.split(r"[/:\s._-]+", work) if tok]
    if not tokens:
        return "unknown"

    if "antigravity" in tokens and any(t in ("neon", "hydrogen", "carbon") for t in tokens):
        return "google_gemini"

    for tok in tokens:
        if tok.startswith("claude") or tok.startswith("anthropic"):
            return "anthropic_claude"
    for tok in tokens:
        if tok.startswith("gemini") or tok.startswith("google"):
            return "google_gemini"
    for tok in tokens:
        if tok.startswith("gpt") or tok.startswith("codex") or tok.startswith("openai") or tok in ("o1", "o3", "o4"):
            return "openai"
    for tok in tokens:
        if tok.startswith("grok") or tok.startswith("xai"):
            return "xai_grok"
    if include_devin:
        for tok in tokens:
            if tok.startswith("devin"):
                return "devin"
    for tok in tokens:
        if (
            tok.startswith("deepseek")
            or tok.startswith("qwen")
            or tok.startswith("llama")
            or tok.startswith("mistral")
            or tok.startswith("ollama")
        ):
            return "open_weights"

    # Provider fallback ONLY for single-vendor providers (never openrouter!)
    if clean_prov and clean_prov != "openrouter":
        if clean_prov == "anthropic":
            return "anthropic_claude"
        if clean_prov == "gemini":
            return "google_gemini"
        if clean_prov == "openai":
            return "openai"
        if clean_prov == "xai":
            return "xai_grok"
        if clean_prov in ("deepseek", "groq", "mistral", "ollama"):
            return "open_weights"

    return "unknown"


def infer_cost_tier(
    provider: str,
    model: str = "",
    base_url: str = "",
    explicit_tier: str | None = None,
) -> str:
    """Infer deterministic cost tier (``zero < low < standard < frontier``)."""
    if explicit_tier is not None and str(explicit_tier).strip().lower() in COST_TIER_RANK:
        return str(explicit_tier).strip().lower()
    prov = str(provider or "local").strip().lower()
    if prov == "local":
        return "zero"
    if base_url:
        try:
            host = (urllib.parse.urlsplit(base_url).hostname or "").strip().lower()
            if host in LOOPBACK_HOSTS:
                return "zero"
        except ValueError:
            pass
    if prov in ("ollama", "lmstudio"):
        return "zero"
    low_m = str(model or "").strip().lower()
    # Evaluate explicit low-cost tier markers (e.g., -mini, -nano, -flash, -haiku, -lite)
    # before frontier family tokens so gpt-5-mini / gpt-6-mini / o4-mini stay in "low".
    if low_m and _LOW_COST_MODEL_RE.search(low_m):
        return "low"
    if low_m and _FRONTIER_MODEL_RE.search(low_m):
        return "frontier"
    spec = PROVIDER_MAP.get(prov)
    if spec and spec.get("cost_tier") in COST_TIER_RANK:
        return str(spec["cost_tier"])
    return "standard"


# ---------------------------------------------------------------------------
# SSRF Guard, Redirect Blocker & Bounded Reader
# ---------------------------------------------------------------------------


def _has_control_chars(value: str) -> bool:
    for ch in value:
        code = ord(ch)
        if code < 0x20 or (0x7F <= code <= 0x9F):
            return True
    return False


def _parse_ip_with_optional_scope(raw: str) -> tuple[ipaddress.IPv4Address | ipaddress.IPv6Address, str] | None:
    clean = str(raw or "").strip()
    if clean.startswith("[") and clean.endswith("]"):
        clean = clean[1:-1]
    if not clean:
        return None
    scope = ""
    if "%" in clean:
        clean, scope = clean.split("%", 1)
    try:
        return ipaddress.ip_address(clean), scope
    except ValueError:
        return None


def _is_blocked_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> str | None:
    if isinstance(ip_obj, ipaddress.IPv6Address):
        mapped = ip_obj.ipv4_mapped
        if mapped is not None:
            return _is_blocked_ip(mapped)
    if ip_obj.is_loopback:
        return "loopback IP"
    if isinstance(ip_obj, ipaddress.IPv4Address):
        if ip_obj in _METADATA_V4_NET:
            return "link-local/metadata IP"
        if ip_obj in _CGNAT_NET:
            return "CGNAT IP"
    if ip_obj.is_link_local:
        return "link-local/metadata IP"
    if ip_obj.is_private:
        return "private IP"
    if ip_obj.is_multicast:
        return "multicast IP"
    if ip_obj.is_reserved:
        return "reserved IP"
    if ip_obj.is_unspecified:
        return "unspecified IP"
    return None


def validate_outbound_llm_url(
    url: str,
    *,
    provider: str = "",
    allow_loopback_http: bool = False,
    resolve_dns: bool = True,
    _allow_official_dns_fallback_for_mocked_transport: bool = False,
) -> str:
    """Validate an LLM endpoint URL against SSRF, scheme, loopback, and DNS rules."""
    if not isinstance(url, str):
        raise LlmRouterConfigError("Endpoint URL must be a string", code="invalid_url")
    if _has_control_chars(url):
        raise LlmRouterConfigError("Endpoint URL must not contain control characters", code="invalid_url")
    cleaned = url.strip()
    if not cleaned:
        raise LlmRouterConfigError("Endpoint URL must not be empty", code="invalid_url")
    if any(ch.isspace() for ch in cleaned):
        raise LlmRouterConfigError("Endpoint URL must not contain whitespace", code="invalid_url")

    try:
        parsed = urllib.parse.urlsplit(cleaned)
    except ValueError as exc:
        raise LlmRouterConfigError(f"Malformed endpoint URL: {exc}", code="invalid_url") from exc

    if parsed.username is not None or parsed.password is not None or "@" in parsed.netloc:
        raise LlmRouterSSRFError("Endpoint URL must not embed credentials", code="ssrf_credentials_denied")

    scheme = parsed.scheme.lower()
    try:
        port = parsed.port
    except ValueError as exc:
        raise LlmRouterConfigError(f"Invalid port in endpoint URL: {exc}", code="invalid_port") from exc

    hostname = (parsed.hostname or "").strip().lower().rstrip(".")
    if not hostname:
        raise LlmRouterConfigError("Endpoint URL is missing a valid hostname", code="invalid_host")

    prov = str(provider or "").strip().lower()
    is_loopback_host = hostname in LOOPBACK_HOSTS
    if prov in ("ollama", "lmstudio") and not is_loopback_host:
        raise LlmRouterSSRFError(
            f"Local provider {prov!r} requires a loopback URL (127.0.0.1 / localhost / ::1), got {hostname!r}",
            code="ssrf_loopback_required",
        )

    if is_loopback_host:
        if not (allow_loopback_http or prov in ("ollama", "lmstudio", "openai_compat")):
            raise LlmRouterSSRFError(
                f"Blocked loopback host {hostname!r} for remote provider {prov or 'custom'!r}",
                code="ssrf_loopback_denied",
            )
        if scheme not in ("http", "https"):
            raise LlmRouterSSRFError(
                f"Loopback URL must use http:// or https:// (got {scheme or 'none'}://)",
                code="ssrf_scheme_denied",
            )
        return cleaned.rstrip("/")

    if scheme != "https":
        raise LlmRouterSSRFError(
            f"Remote LLM URL must use https:// (got {scheme or 'none'}://)",
            code="ssrf_scheme_denied",
        )

    unquoted_host = urllib.parse.unquote(hostname)
    parsed_literal = _parse_ip_with_optional_scope(unquoted_host)
    if parsed_literal is not None:
        ip_obj, scope = parsed_literal
        reason = "scoped IPv6 literal" if scope else (_is_blocked_ip(ip_obj) or "direct IP literal")
        raise LlmRouterSSRFError(
            f"Blocked {reason} in remote LLM URL",
            code="ssrf_ip_denied",
        )

    if hostname in _BLOCKED_HOSTNAMES or hostname.endswith((".localhost", ".local", ".internal")):
        raise LlmRouterSSRFError(
            f"Blocked local/metadata host: {hostname}",
            code="ssrf_host_denied",
        )

    if not resolve_dns:
        return cleaned.rstrip("/")

    target_port = port or 443
    try:
        addr_infos = socket.getaddrinfo(hostname, target_port, type=socket.SOCK_STREAM)
    except OSError as exc:
        if _allow_official_dns_fallback_for_mocked_transport and hostname in _OFFICIAL_PROVIDER_HOSTS:
            return cleaned.rstrip("/")
        raise LlmRouterSSRFError(
            f"DNS resolution failed for LLM host {hostname!r}: {exc}",
            code="ssrf_dns_failed",
        ) from exc

    if not addr_infos:
        raise LlmRouterSSRFError(
            f"DNS resolution returned no addresses for LLM host {hostname!r}",
            code="ssrf_dns_empty",
        )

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
            raise LlmRouterSSRFError(
                f"Unparseable resolved IP for {hostname!r}: {raw_ip!r}",
                code="ssrf_dns_unparseable",
            )
        ip_obj, scope = parsed_resolved
        if scope:
            raise LlmRouterSSRFError(
                f"Blocked scoped IPv6 resolution for {hostname!r}",
                code="ssrf_dns_scoped",
            )
        reason = _is_blocked_ip(ip_obj)
        if reason is not None:
            raise LlmRouterSSRFError(
                f"Blocked DNS resolution to {reason} for {hostname!r}",
                code="ssrf_dns_private_ip",
            )

    return cleaned.rstrip("/")


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Fail-closed redirect blocker for all LLM HTTP requests (loopback + remote POST)."""

    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: Any,
        code: int,
        msg: str,
        headers: Any,
        newurl: str,
    ) -> urllib.request.Request | None:
        if fp is not None:
            try:
                fp.close()
            except Exception:
                pass
        raise LlmRouterSSRFError(
            f"Blocked HTTP {code} redirect on LLM request to preserve credentials and SSRF invariants",
            code="ssrf_redirect_blocked",
        )


def _build_llm_opener(*, is_loopback: bool) -> urllib.request.OpenerDirector:
    """Build an ``OpenerDirector`` with proxy bypass on loopback and redirects disabled."""
    if urllib.request.build_opener is not _ORIG_BUILD_OPENER:
        # Preserve test monkeypatches on urllib.request.build_opener while keeping proxy bypass arg shape
        if is_loopback:
            return urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirectHandler())
        return urllib.request.build_opener(_NoRedirectHandler())
    opener = urllib.request.OpenerDirector()
    opener.add_handler(urllib.request.UnknownHandler())
    if is_loopback:
        opener.add_handler(urllib.request.ProxyHandler({}))
        opener.add_handler(urllib.request.HTTPHandler())
    opener.add_handler(urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    opener.add_handler(urllib.request.HTTPDefaultErrorHandler())
    opener.add_handler(_NoRedirectHandler())
    opener.add_handler(urllib.request.HTTPErrorProcessor())
    return opener


def _read_bounded_response(resp: Any, *, max_bytes: int = MAX_RESPONSE_BYTES) -> bytes:
    """Read HTTP response capped at ``max_bytes`` (fail loud on oversize)."""
    read_fn = getattr(resp, "read", None)
    if not callable(read_fn):
        raise LlmRouterError("Invalid HTTP response object (missing read())", code="invalid_response")
    accepts_size = False
    try:
        sig = inspect.signature(read_fn)
        accepts_size = any(
            p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD, inspect.Parameter.VAR_POSITIONAL)
            for p in sig.parameters.values()
        )
    except (TypeError, ValueError):
        accepts_size = True
    raw_bytes = read_fn(max_bytes + 1) if accepts_size else read_fn()
    if not isinstance(raw_bytes, (bytes, bytearray)):
        raise LlmRouterError("Invalid HTTP response body type", code="invalid_response")
    if len(raw_bytes) > max_bytes:
        raise LlmRouterError(
            f"LLM response exceeded {max_bytes // (1024 * 1024)} MiB hard cap",
            code="response_too_large",
        )
    return bytes(raw_bytes)


_INLINE_KV_SECRET_RE = re.compile(
    r"(?i)((?:x-api-key|x-goog-api-key|api[_-]?key|access[_-]?token|secret[_-]?key|client[_-]?secret|authorization)\s*[:=]\s*['\"]?)[A-Za-z0-9._+/=-]{8,}"
)


def _redact_http_error_text(text: str) -> str:
    clean = cns_security.sanitize_untrusted_text(str(text or ""))
    clean = cns_secret_patterns.redact_secrets(clean)
    clean = _INLINE_KV_SECRET_RE.sub(r"\1[REDACTED]", clean)
    return clean


def _extract_http_error_detail(exc: urllib.error.HTTPError) -> str:
    """Read and redact an ``HTTPError`` body so diagnostics never leak secrets or mask errors."""
    status = getattr(exc, "code", None)
    reason = str(getattr(exc, "reason", "") or "").strip()
    detail = ""
    try:
        raw_bytes = exc.read(2048) if hasattr(exc, "read") else b""
        if isinstance(raw_bytes, bytes) and raw_bytes:
            raw_text = raw_bytes.decode("utf-8", errors="replace").strip()
            try:
                parsed = json.loads(raw_text)
                if isinstance(parsed, dict):
                    err_obj = parsed.get("error")
                    if isinstance(err_obj, dict) and err_obj.get("message"):
                        detail = str(err_obj["message"])
                    elif isinstance(err_obj, str):
                        detail = err_obj
                    elif parsed.get("message"):
                        detail = str(parsed["message"])
                    elif parsed.get("detail"):
                        detail = str(parsed["detail"])
            except json.JSONDecodeError:
                pass
            if not detail:
                detail = " ".join(raw_text.split())
    except Exception:
        detail = ""
    if detail:
        clean_detail = _redact_http_error_text(detail)[:360]
        return f"HTTP {status}: {clean_detail}" if status else clean_detail
    safe_reason = _redact_http_error_text(reason or str(exc))
    return f"HTTP {status} {safe_reason}".strip() if status else safe_reason


def _send_http_json(
    url: str,
    payload: dict[str, Any],
    headers: dict[str, str],
    *,
    provider: str,
    timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
    resolve_dns: bool = True,
) -> tuple[dict[str, Any] | None, int | None, str, str]:
    """Send SSRF-validated POST JSON request; return ``(data, http_status, error_code, error_msg)``."""
    mocked_urlopen = urllib.request.urlopen is not _ORIG_URLOPEN
    mocked_opener = urllib.request.build_opener is not _ORIG_BUILD_OPENER
    try:
        safe_url = validate_outbound_llm_url(
            url,
            provider=provider,
            allow_loopback_http=False,
            resolve_dns=resolve_dns,
            _allow_official_dns_fallback_for_mocked_transport=(mocked_urlopen or mocked_opener),
        )
    except LlmRouterError as exc:
        return None, None, exc.code, str(exc)

    parsed_u = urllib.parse.urlsplit(safe_url)
    is_loopback = (parsed_u.hostname or "").lower() in LOOPBACK_HOSTS
    req = urllib.request.Request(
        safe_url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    timeout_s = max(5, min(180, int(timeout_seconds)))

    try:
        if mocked_urlopen and not mocked_opener:
            # Respect tests that monkeypatch urllib.request.urlopen directly
            with urllib.request.urlopen(req, timeout=timeout_s) as resp:  # noqa: S310
                raw = _read_bounded_response(resp)
        else:
            opener = _build_llm_opener(is_loopback=is_loopback)
            with opener.open(req, timeout=timeout_s) as resp:
                raw = _read_bounded_response(resp)
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict):
            return None, 200, "invalid_json", f"Unexpected non-object JSON response from {provider}"
        return data, 200, "", ""
    except LlmRouterError as exc:
        return None, None, exc.code, str(exc)
    except urllib.error.HTTPError as exc:
        status_code = getattr(exc, "code", None)
        return None, status_code, f"http_{status_code or 'error'}", _extract_http_error_detail(exc)
    except (OSError, urllib.error.URLError, json.JSONDecodeError) as exc:
        safe_err = cns_secret_patterns.redact_secrets(str(exc))
        return None, None, "transport_error", f"Could not reach {provider or 'provider'} ({safe_err})"


# ---------------------------------------------------------------------------
# Primary Repo Resolution, 0o600 Storage & Non-Nested Locking
# ---------------------------------------------------------------------------


def _resolve_primary_repo_root(repo_root: Path | str) -> Path:
    raw = Path(repo_root).expanduser()
    if raw.is_symlink():
        raise LlmRouterConfigError(f"Refusing symlinked repo_root: {raw}", code="symlink_refused")
    resolved = raw.resolve()
    try:
        import cns_board

        return cns_board.resolve_primary_repo_root(resolved)
    except Exception:
        return resolved


def _global_settings_path() -> Path:
    override = (
        os.environ.get("CNS_GLOBAL_SETTINGS_PATH", "").strip()
        or os.environ.get("EOS_GLOBAL_SETTINGS_PATH", "").strip()
    )
    if override:
        return Path(override).expanduser().resolve()
    env_home = (
        os.environ.get("CNS_GLOBAL_HOME", "").strip()
        or os.environ.get("EOS_GLOBAL_HOME", "").strip()
    )
    if env_home:
        return (Path(env_home).expanduser().resolve() / "settings.json").resolve()
    cand_new = (Path.home() / ".cns" / "settings.json").resolve()
    if cand_new.exists():
        return cand_new
    cand_old = (Path.home() / ".eos" / "settings.json").resolve()
    if cand_old.exists():
        return cand_old
    return cand_new


def _repo_local_dir(repo_root: Path | str) -> Path:
    root = _resolve_primary_repo_root(repo_root)
    try:
        import cns_config as _mg_cfg  # type: ignore[import-not-found]
    except ImportError:  # pragma: no cover - package-relative fallback
        from . import cns_config as _mg_cfg  # type: ignore[no-redef]
    return _mg_cfg.resolve_repo_state_dir(root, ".cns-local", ".eos-local")


def models_config_path(repo_root: Path | str) -> Path:
    """Return the primary repo's gitignored ``.cns-local/models.json`` (or ``.eos-local/models.json``) path."""
    return _repo_local_dir(repo_root) / "models.json"


def _models_lock_path(repo_root: Path | str) -> Path:
    return _repo_local_dir(repo_root) / "models.lock"


def _legacy_repo_chat_settings_path(repo_root: Path | str) -> Path:
    root = _resolve_primary_repo_root(repo_root)
    cand_new = root / ".cns-chat" / "settings.json"
    if cand_new.exists():
        return cand_new
    return root / ".eos-chat" / "settings.json"


_MODELS_LOCK_GUARD = threading.Lock()
_MODELS_THREAD_LOCKS: dict[Path, threading.RLock] = {}
_MODELS_THREAD_STATE = threading.local()


@contextlib.contextmanager
def models_lock(repo_root: Path | str) -> Iterator[Path]:
    """Acquire strictly non-nested POSIX ``flock`` on ``.eos-local/models.lock``."""
    lock_file = _models_lock_path(repo_root).resolve()
    local_dir = lock_file.parent
    if local_dir.is_symlink() or lock_file.is_symlink():
        raise LlmRouterConfigError(f"Refusing symlinked .eos-local lock path: {lock_file}", code="symlink_refused")
    local_dir.mkdir(parents=True, exist_ok=True)
    held: set[Path] | None = getattr(_MODELS_THREAD_STATE, "held_locks", None)
    if held is None:
        held = set()
        _MODELS_THREAD_STATE.held_locks = held
    if lock_file in held:
        yield lock_file
        return
    with _MODELS_LOCK_GUARD:
        rlock = _MODELS_THREAD_LOCKS.get(lock_file)
        if rlock is None:
            rlock = threading.RLock()
            _MODELS_THREAD_LOCKS[lock_file] = rlock
    with rlock:
        with lock_file.open("a+", encoding="utf-8") as fh:
            if _fcntl is not None:
                _fcntl.flock(fh.fileno(), _fcntl.LOCK_EX)
            held.add(lock_file)
            try:
                yield lock_file
            finally:
                held.discard(lock_file)
                if _fcntl is not None:
                    _fcntl.flock(fh.fileno(), _fcntl.LOCK_UN)


def _read_json_mapping_safe(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    if path.is_symlink() or not path.is_file():
        raise LlmRouterConfigError(f"Refusing symlinked or non-file config: {path}", code="symlink_refused")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise LlmRouterConfigError(f"Invalid JSON in {path}: {exc}", code="invalid_json") from exc
    if not isinstance(data, dict):
        raise LlmRouterConfigError(f"Config {path} must be a JSON object", code="invalid_json")
    return data


def _write_json_0600(path: Path, payload: dict[str, Any]) -> None:
    if path.is_symlink() or (path.parent.exists() and path.parent.is_symlink()):
        raise LlmRouterConfigError(f"Refusing symlinked config path: {path}", code="symlink_refused")
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    if "mode" in inspect.signature(atomic_write_text).parameters:
        atomic_write_text(path, text, encoding="utf-8", mode=0o600)
    else:
        atomic_write_text(path, text, encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


# ---------------------------------------------------------------------------
# Profile & Config Sanitization, Presets & Layering
# ---------------------------------------------------------------------------


def _validate_api_key_env(raw_val: Any) -> str:
    env_name = str(raw_val or "").strip()
    if not env_name:
        return ""
    if cns_secret_patterns.has_raw_credential(env_name) or not SAFE_ENV_VAR_RE.fullmatch(env_name):
        raise LlmRouterConfigError(
            "api_key_env must be an environment variable name (e.g. OPENROUTER_API_KEY), never a raw secret.",
            code="invalid_api_key_env",
        )
    return env_name


def sanitize_profile(name: str, raw: Mapping[str, Any], *, resolve_dns: bool = False) -> dict[str, Any]:
    """Validate and normalize one named model profile without ever storing raw API keys."""
    clean_name = str(name or "").strip()
    if not SAFE_PROFILE_NAME_RE.fullmatch(clean_name):
        raise LlmRouterConfigError(f"Invalid model profile name: {clean_name!r}", code="invalid_profile_name")
    if not isinstance(raw, Mapping):
        raise LlmRouterConfigError(f"Profile {clean_name!r} must be an object", code="invalid_profile")

    for forbidden_key in ("api_key", "secret", "token", "password", "raw_key"):
        if forbidden_key in raw and str(raw.get(forbidden_key) or "").strip():
            raise LlmRouterConfigError(
                f"Profile {clean_name!r} must not store raw secret field {forbidden_key!r}; use api_key_env.",
                code="raw_secret_forbidden",
            )

    provider = str(raw.get("provider") or "local").strip().lower()
    if provider not in PROVIDER_MAP:
        raise LlmRouterConfigError(f"Unknown provider {provider!r} on profile {clean_name!r}", code="invalid_provider")
    spec = PROVIDER_MAP[provider]

    model = str(raw.get("model") if raw.get("model") is not None else spec["default_model"]).strip()[:180]
    if not model:
        model = str(spec["default_model"])

    if "base_url" in raw and raw.get("base_url") is not None:
        base_url = str(raw.get("base_url") or "").strip()[:300]
    else:
        base_url = str(spec["default_base_url"])

    if base_url:
        base_url = validate_outbound_llm_url(
            base_url,
            provider=provider,
            allow_loopback_http=False,
            resolve_dns=resolve_dns,
        )
    elif provider != "local":
        base_url = str(spec["default_base_url"])

    if "api_key_env" in raw and raw.get("api_key_env") is not None:
        api_key_env = _validate_api_key_env(raw.get("api_key_env"))
    else:
        api_key_env = str(spec["default_api_key_env"])

    raw_tier = raw.get("cost_tier")
    if raw_tier is not None and str(raw_tier).strip():
        tier_clean = str(raw_tier).strip().lower()
        if tier_clean not in COST_TIER_RANK:
            raise LlmRouterConfigError(f"Invalid cost_tier {raw_tier!r} on profile {clean_name!r}", code="invalid_cost_tier")
        cost_tier = tier_clean
    else:
        cost_tier = infer_cost_tier(provider, model, base_url)

    # Frontier profiles default allow_card_override=False unless explicitly set True
    if "allow_card_override" in raw and raw.get("allow_card_override") is not None:
        allow_card_override = bool(raw.get("allow_card_override"))
    else:
        allow_card_override = cost_tier != "frontier"

    data_collection = str(raw.get("data_collection") or "").strip().lower()
    if data_collection not in ("", "deny", "allow"):
        data_collection = ""

    raw_timeout = raw.get("timeout_seconds")
    try:
        timeout_seconds = max(5, min(180, int(raw_timeout))) if raw_timeout not in (None, "") else DEFAULT_TIMEOUT_SECONDS
    except (TypeError, ValueError):
        timeout_seconds = DEFAULT_TIMEOUT_SECONDS

    raw_max_tok = raw.get("max_tokens")
    max_tokens: int | None = None
    if raw_max_tok not in (None, "") and not isinstance(raw_max_tok, bool):
        try:
            max_tokens = max(64, min(131072, int(raw_max_tok)))
        except (TypeError, ValueError):
            max_tokens = None

    enabled = bool(raw.get("enabled", True))
    env_present = bool(os.environ.get(api_key_env, "").strip()) if api_key_env else (not spec["requires_key"])

    out: dict[str, Any] = {
        "name": clean_name,
        "provider": provider,
        "provider_kind": spec["kind"],
        "provider_label": spec["label"],
        "model": model,
        "base_url": base_url,
        "api_key_env": api_key_env,
        "requires_key": bool(spec["requires_key"]),
        "api_key_present": env_present,
        "cost_tier": cost_tier,
        "allow_card_override": allow_card_override,
        "data_collection": data_collection,
        "timeout_seconds": timeout_seconds,
        "enabled": enabled,
        "model_family": resolve_model_family(model, provider=provider),
    }
    if max_tokens is not None:
        out["max_tokens"] = max_tokens
    return out


def _default_local_profile() -> dict[str, Any]:
    return sanitize_profile(
        "local_default",
        {
            "provider": "local",
            "model": "eos-local",
            "base_url": "",
            "api_key_env": "",
            "cost_tier": "zero",
            "allow_card_override": True,
            "enabled": True,
        },
    )


def _normalize_caps(raw_caps: Any) -> dict[str, Any]:
    caps = raw_caps if isinstance(raw_caps, Mapping) else {}

    def _opt_pos_float(val: Any) -> float | None:
        if val is None or isinstance(val, bool) or val == "":
            return None
        try:
            num = float(val)
        except (TypeError, ValueError) as exc:
            raise LlmRouterConfigError(f"Invalid USD cap {val!r}", code="invalid_cap") from exc
        if not math.isfinite(num) or num < 0.0:
            raise LlmRouterConfigError(f"USD cap must be finite non-negative, got {val!r}", code="invalid_cap")
        return round(num, 6)

    def _opt_pos_int(val: Any, default: int | None = None) -> int | None:
        if val is None or isinstance(val, bool) or val == "":
            return default
        try:
            num = int(val)
        except (TypeError, ValueError) as exc:
            raise LlmRouterConfigError(f"Invalid token cap {val!r}", code="invalid_cap") from exc
        if num <= 0:
            raise LlmRouterConfigError(f"Token cap must be positive, got {val!r}", code="invalid_cap")
        return num

    return {
        "max_usd_per_day": _opt_pos_float(caps.get("max_usd_per_day")),
        "max_usd_per_card": _opt_pos_float(caps.get("max_usd_per_card")),
        "max_tokens_per_call": _opt_pos_int(caps.get("max_tokens_per_call"), DEFAULT_MAX_TOKENS_PER_CALL),
    }


def _default_models_doc() -> dict[str, Any]:
    return {
        "version": 1,
        "active_preset": "local_only",
        "allow_fallback_cost_escalation": False,
        "profiles": {
            "local_default": {
                "provider": "local",
                "model": "eos-local",
                "base_url": "",
                "api_key_env": "",
                "cost_tier": "zero",
                "allow_card_override": True,
                "enabled": True,
            }
        },
        "surfaces": {s: {"profile": "local_default", "fallbacks": []} for s in TASK_SURFACES},
        "caps": {
            "max_usd_per_day": None,
            "max_usd_per_card": None,
            "max_tokens_per_call": DEFAULT_MAX_TOKENS_PER_CALL,
        },
    }


def _merge_legacy_flat_settings(raw_flat: Mapping[str, Any]) -> dict[str, Any] | None:
    if not raw_flat:
        return None
    prov = str(raw_flat.get("provider") or "").strip().lower()
    if not prov or prov == "local" or prov not in PROVIDER_MAP:
        return None
    spec = PROVIDER_MAP[prov]
    return {
        "provider": prov,
        "model": str(raw_flat.get("model") or spec["default_model"]).strip(),
        "base_url": str(raw_flat.get("base_url") if "base_url" in raw_flat else spec["default_base_url"]).strip(),
        "api_key_env": str(raw_flat.get("api_key_env") if "api_key_env" in raw_flat else spec["default_api_key_env"]).strip(),
        "allow_card_override": True,
        "enabled": True,
    }


def _card_is_untrusted(card_meta: Mapping[str, Any] | None, *, is_quarantined: bool = False) -> bool:
    if is_quarantined:
        return True
    if not isinstance(card_meta, Mapping):
        return False
    if bool(card_meta.get("quarantine")):
        return True
    stream = str(card_meta.get("stream") or "").strip().lower()
    if stream in ("inbox", "triage_inbox"):
        return True
    trust_tier = str(card_meta.get("trust_tier") or "").strip().lower()
    if trust_tier in ("quarantined", "untrusted", "inbox"):
        return True
    if card_meta.get("source_channel") and not bool(card_meta.get("human_promoted")):
        return True
    return False


def load_effective_models_config(
    repo_root: Path | str,
    *,
    surface: str | None = None,
    card_meta: Mapping[str, Any] | None = None,
    is_quarantined: bool = False,
) -> dict[str, Any]:
    """Load layered model-routing config without ever exposing raw secret values.

    Precedence:
    1. Built-in ``$0`` ``local`` (``local_default``)
    2. Global ``~/.eos/settings.json`` (legacy flat keys + optional ``models`` section)
    3. Legacy repo ``.eos-chat/settings.json`` (flat keys)
    4. Primary-repo-resolved ``0o600`` ``.eos-local/models.json``
    5. Environment overrides (``CNS_ROUTER_PROFILE``, ``CNS_CHAT_PROVIDER`` / ``CNS_CHAT_MODEL`` / ...)
    6. Trust-gated card ``model_profile:`` (blocked on quarantined/inbox cards & ``frontier`` defaults)
    """
    primary_root = _resolve_primary_repo_root(repo_root)
    global_path = _global_settings_path()
    legacy_repo_path = _legacy_repo_chat_settings_path(primary_root)
    models_path = models_config_path(primary_root)

    global_raw = _read_json_mapping_safe(global_path) if global_path.exists() else {}
    legacy_repo_raw = _read_json_mapping_safe(legacy_repo_path) if legacy_repo_path.exists() else {}
    repo_models_raw = _read_json_mapping_safe(models_path) if models_path.exists() else {}

    profiles: dict[str, dict[str, Any]] = {"local_default": _default_local_profile()}
    surfaces: dict[str, dict[str, Any]] = {
        s: {"profile": "local_default", "fallbacks": []} for s in TASK_SURFACES
    }
    caps = _normalize_caps({})
    allow_escalation = False
    active_preset = "local_only"
    source = "default"

    # Layer 2: ~/.eos/settings.json (optional models sub-doc; legacy flat keys apply ONLY when "models" is absent)
    has_global_models = isinstance(global_raw.get("models"), Mapping)
    if has_global_models:
        gm = global_raw["models"]
        for pname, pcfg in (gm.get("profiles") or {}).items():
            if isinstance(pcfg, Mapping):
                profiles[str(pname)] = sanitize_profile(str(pname), pcfg)
        for sname, scfg in (gm.get("surfaces") or {}).items():
            if sname in TASK_SURFACES and isinstance(scfg, Mapping):
                prof_ref = str(scfg.get("profile") or "local_default").strip()
                fbs = [str(f).strip() for f in (scfg.get("fallbacks") or []) if str(f).strip()]
                surfaces[sname] = {"profile": prof_ref, "fallbacks": fbs[: MAX_FALLBACK_HOPS - 1]}
        if isinstance(gm.get("caps"), Mapping):
            caps = _normalize_caps(gm["caps"])
        if "allow_fallback_cost_escalation" in gm:
            allow_escalation = bool(gm["allow_fallback_cost_escalation"])
        if gm.get("active_preset"):
            active_preset = str(gm["active_preset"]).strip()
        source = "global"
    else:
        legacy_global_prof = _merge_legacy_flat_settings(global_raw)
        if legacy_global_prof is not None:
            profiles["legacy_default"] = sanitize_profile("legacy_default", legacy_global_prof)
            if not repo_models_raw:
                surfaces["dashboard_chat"] = {"profile": "legacy_default", "fallbacks": []}
            source = "global"

    # Layer 3: legacy repo .eos-chat/settings.json (apply ONLY when neither global models nor repo models sets dashboard_chat)
    global_sets_dashboard = has_global_models and isinstance(
        (global_raw["models"].get("surfaces") or {}).get("dashboard_chat"),
        Mapping,
    )
    repo_sets_dashboard = isinstance(repo_models_raw, Mapping) and isinstance(
        (repo_models_raw.get("surfaces") or {}).get("dashboard_chat"),
        Mapping,
    )
    if not global_sets_dashboard and not repo_sets_dashboard:
        legacy_repo_prof = _merge_legacy_flat_settings(legacy_repo_raw)
        if legacy_repo_prof is not None:
            profiles["legacy_default"] = sanitize_profile("legacy_default", legacy_repo_prof)
            if not repo_models_raw:
                surfaces["dashboard_chat"] = {"profile": "legacy_default", "fallbacks": []}
            source = "legacy_repo"

    # Layer 4: primary-repo .eos-local/models.json
    if repo_models_raw:
        if isinstance(repo_models_raw.get("profiles"), Mapping):
            for pname, pcfg in repo_models_raw["profiles"].items():
                if isinstance(pcfg, Mapping):
                    profiles[str(pname)] = sanitize_profile(str(pname), pcfg)
        if isinstance(repo_models_raw.get("surfaces"), Mapping):
            for sname, scfg in repo_models_raw["surfaces"].items():
                if sname in TASK_SURFACES and isinstance(scfg, Mapping):
                    prof_ref = str(scfg.get("profile") or "local_default").strip()
                    fbs = [str(f).strip() for f in (scfg.get("fallbacks") or []) if str(f).strip()]
                    surfaces[sname] = {"profile": prof_ref, "fallbacks": fbs[: MAX_FALLBACK_HOPS - 1]}
        if isinstance(repo_models_raw.get("caps"), Mapping):
            caps = _normalize_caps(repo_models_raw["caps"])
        if "allow_fallback_cost_escalation" in repo_models_raw:
            allow_escalation = bool(repo_models_raw["allow_fallback_cost_escalation"])
        if repo_models_raw.get("active_preset"):
            active_preset = str(repo_models_raw["active_preset"]).strip()
        source = "repo"

    # Layer 5: env overrides
    env_profile = (os.environ.get("CNS_ROUTER_PROFILE") or os.environ.get("EOS_ROUTER_PROFILE") or "").strip()
    env_provider = (os.environ.get("CNS_CHAT_PROVIDER") or os.environ.get("EOS_CHAT_PROVIDER") or "").strip().lower()
    env_model = (os.environ.get("CNS_CHAT_MODEL") or os.environ.get("EOS_CHAT_MODEL") or "").strip()
    env_base = (os.environ.get("CNS_CHAT_BASE_URL") or os.environ.get("EOS_CHAT_BASE_URL") or "").strip()
    env_key_env = (os.environ.get("CNS_CHAT_API_KEY_ENV") or os.environ.get("EOS_CHAT_API_KEY_ENV") or "").strip()
    if env_provider in PROVIDER_MAP or env_model or env_base or env_key_env:
        base_prov = env_provider if env_provider in PROVIDER_MAP else "openai_compat"
        spec = PROVIDER_MAP[base_prov]
        profiles["env_override"] = sanitize_profile(
            "env_override",
            {
                "provider": base_prov,
                "model": env_model or spec["default_model"],
                "base_url": env_base or spec["default_base_url"],
                "api_key_env": env_key_env or spec["default_api_key_env"],
            },
        )
        surfaces["dashboard_chat"] = {"profile": "env_override", "fallbacks": surfaces["dashboard_chat"]["fallbacks"]}
        source = "env"

    if env_profile and env_profile in profiles:
        if surface and surface in TASK_SURFACES:
            surfaces[surface] = {"profile": env_profile, "fallbacks": surfaces[surface]["fallbacks"]}
        else:
            surfaces["dashboard_chat"] = {"profile": env_profile, "fallbacks": surfaces["dashboard_chat"]["fallbacks"]}
        source = "env"

    # Layer 6: trust-gated card model_profile: override inspection
    card_override_requested = False
    card_override_profile = ""
    card_override_allowed = True
    card_override_reason = ""
    if isinstance(card_meta, Mapping) and str(card_meta.get("model_profile") or "").strip():
        card_override_requested = True
        card_override_profile = str(card_meta.get("model_profile") or "").strip()
        if _card_is_untrusted(card_meta, is_quarantined=is_quarantined):
            card_override_allowed = False
            card_override_reason = "quarantined_or_untrusted_card_cannot_override_model_profile"
        elif card_override_profile not in profiles:
            card_override_allowed = False
            card_override_reason = f"unknown_card_model_profile:{card_override_profile}"
        elif not bool(profiles[card_override_profile].get("allow_card_override", False)):
            card_override_allowed = False
            card_override_reason = f"profile_forbids_card_override:{card_override_profile}"

    eff_surface = surface if surface in ALL_TASK_SURFACES else "dashboard_chat"
    surface_cfg = (
        dict(surfaces[eff_surface])
        if eff_surface in surfaces
        else {"profile": "local_default", "fallbacks": []}
    )
    selected_profile_name = surface_cfg["profile"]
    if card_override_requested and card_override_allowed and card_override_profile in profiles:
        selected_profile_name = card_override_profile

    if selected_profile_name not in profiles:
        selected_profile_name = "local_default"

    return {
        "version": 1,
        "repo_root": str(primary_root),
        "models_config_path": str(models_path),
        "global_settings_path": str(global_path),
        "source": source,
        "active_preset": active_preset,
        "allow_fallback_cost_escalation": allow_escalation,
        "profiles": profiles,
        "surfaces": surfaces,
        "caps": caps,
        "providers": PROVIDER_CATALOG,
        "selected_surface": eff_surface,
        "selected_profile": selected_profile_name,
        "selected_profile_config": profiles[selected_profile_name],
        "card_override": {
            "requested": card_override_requested,
            "profile": card_override_profile,
            "allowed": card_override_allowed,
            "reason": card_override_reason,
        },
    }


def apply_preset_config(preset_name: str, existing: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Build a preset configuration (``local_only`` or ``local_first_3_tier``)."""
    clean_preset = str(preset_name or "").strip().lower()
    base = copy.deepcopy(dict(existing or _default_models_doc()))
    profiles = dict(base.get("profiles") or {})
    if "local_default" not in profiles:
        profiles["local_default"] = _default_models_doc()["profiles"]["local_default"]

    if clean_preset in ("local_only", "local", "zero_cost"):
        base["active_preset"] = "local_only"
        base["allow_fallback_cost_escalation"] = False
        base["profiles"] = profiles
        base["surfaces"] = {s: {"profile": "local_default", "fallbacks": []} for s in TASK_SURFACES}
        return base

    if clean_preset in ("local_first_3_tier", "3_tier", "three_tier"):
        profiles.setdefault(
            "local_ollama",
            {
                "provider": "ollama",
                "model": "qwen2.5:14b",
                "base_url": "http://127.0.0.1:11434/v1",
                "api_key_env": "",
                "cost_tier": "zero",
                "allow_card_override": True,
                "enabled": True,
            },
        )
        profiles.setdefault(
            "low_tier",
            {
                "provider": "openrouter",
                "model": "openai/gpt-4.1-mini",
                "base_url": "https://openrouter.ai/api/v1",
                "api_key_env": "OPENROUTER_API_KEY",
                "cost_tier": "low",
                "allow_card_override": True,
                "data_collection": "deny",
                "enabled": True,
            },
        )
        profiles.setdefault(
            "standard_tier",
            {
                "provider": "openrouter",
                "model": "anthropic/claude-sonnet-4",
                "base_url": "https://openrouter.ai/api/v1",
                "api_key_env": "OPENROUTER_API_KEY",
                "cost_tier": "standard",
                "allow_card_override": True,
                "data_collection": "deny",
                "enabled": True,
            },
        )
        profiles.setdefault(
            "verifier_tier",
            {
                "provider": "gemini",
                "model": "gemini-2.5-flash",
                "base_url": "https://generativelanguage.googleapis.com/v1beta",
                "api_key_env": "GEMINI_API_KEY",
                "cost_tier": "low",
                "allow_card_override": False,
                "enabled": True,
            },
        )
        base["active_preset"] = "local_first_3_tier"
        base["profiles"] = profiles
        base["surfaces"] = {
            "dashboard_chat": {"profile": "low_tier", "fallbacks": ["local_ollama", "local_default"]},
            "email_cos": {"profile": "low_tier", "fallbacks": ["local_ollama", "local_default"]},
            "inbox_triage": {"profile": "local_ollama", "fallbacks": ["local_default"]},
            "autopilot_reflex": {"profile": "local_ollama", "fallbacks": ["local_default"]},
            "headless_worker": {"profile": "standard_tier", "fallbacks": ["low_tier", "local_default"]},
            "cross_model_verifier": {"profile": "verifier_tier", "fallbacks": ["local_default"]},
            "summarizer_and_digest": {"profile": "local_ollama", "fallbacks": ["local_default"]},
        }
        return base

    raise LlmRouterConfigError(
        f"Unknown model router preset {preset_name!r} (expected 'local_only' or 'local_first_3_tier')",
        code="invalid_preset",
    )


def save_models_config(
    repo_root: Path | str,
    payload: Mapping[str, Any],
    *,
    merge: bool = True,
) -> dict[str, Any]:
    """Validate and atomically save ``0o600`` ``.eos-local/models.json`` under non-nested lock."""
    if not isinstance(payload, Mapping):
        raise LlmRouterConfigError("models config payload must be an object", code="invalid_payload")
    primary_root = _resolve_primary_repo_root(repo_root)
    target = models_config_path(primary_root)

    with models_lock(primary_root):
        if merge and target.exists():
            current = _read_json_mapping_safe(target)
        else:
            current = _default_models_doc()

        doc: dict[str, Any] = {
            "version": 1,
            "active_preset": str(current.get("active_preset") or "local_only"),
            "allow_fallback_cost_escalation": bool(current.get("allow_fallback_cost_escalation", False)),
            "profiles": dict(current.get("profiles") or _default_models_doc()["profiles"]),
            "surfaces": dict(current.get("surfaces") or _default_models_doc()["surfaces"]),
            "caps": dict(current.get("caps") or _default_models_doc()["caps"]),
        }

        if payload.get("preset"):
            doc = apply_preset_config(str(payload["preset"]), doc)

        if "allow_fallback_cost_escalation" in payload:
            doc["allow_fallback_cost_escalation"] = bool(payload["allow_fallback_cost_escalation"])

        if "active_preset" in payload and payload["active_preset"]:
            doc["active_preset"] = str(payload["active_preset"]).strip()[:64]

        if "profiles" in payload:
            raw_profiles = payload["profiles"]
            if not isinstance(raw_profiles, Mapping):
                raise LlmRouterConfigError("'profiles' must be an object", code="invalid_profiles")
            new_profiles = dict(doc["profiles"]) if merge else {"local_default": _default_models_doc()["profiles"]["local_default"]}
            for pname, pcfg in raw_profiles.items():
                if pcfg is None:
                    if str(pname) != "local_default":
                        new_profiles.pop(str(pname), None)
                    continue
                sanitized = sanitize_profile(str(pname), pcfg)
                # Persist minimal clean config without transient api_key_present state
                stored = {
                    "provider": sanitized["provider"],
                    "model": sanitized["model"],
                    "base_url": sanitized["base_url"],
                    "api_key_env": sanitized["api_key_env"],
                    "cost_tier": sanitized["cost_tier"],
                    "allow_card_override": sanitized["allow_card_override"],
                    "data_collection": sanitized["data_collection"],
                    "timeout_seconds": sanitized["timeout_seconds"],
                    "enabled": sanitized["enabled"],
                }
                if "max_tokens" in sanitized:
                    stored["max_tokens"] = sanitized["max_tokens"]
                new_profiles[sanitized["name"]] = stored
            doc["profiles"] = new_profiles

        if "surfaces" in payload:
            raw_surfaces = payload["surfaces"]
            if not isinstance(raw_surfaces, Mapping):
                raise LlmRouterConfigError("'surfaces' must be an object", code="invalid_surfaces")
            for sname, scfg in raw_surfaces.items():
                if sname not in TASK_SURFACES:
                    if sname in RESERVED_TASK_SURFACES:
                        raise LlmRouterConfigError(
                            f"Surface {sname!r} is reserved for v1.10.0 Companion Node",
                            code="reserved_surface",
                        )
                    raise LlmRouterConfigError(f"Unknown task surface {sname!r}", code="invalid_surface")
                if not isinstance(scfg, Mapping):
                    raise LlmRouterConfigError(f"Surface {sname!r} config must be an object", code="invalid_surface")
                prof_ref = str(scfg.get("profile") or "local_default").strip()
                if prof_ref not in doc["profiles"]:
                    raise LlmRouterConfigError(
                        f"Surface {sname!r} references unknown profile {prof_ref!r}",
                        code="unknown_profile",
                    )
                raw_fbs = scfg.get("fallbacks") or []
                if not isinstance(raw_fbs, (list, tuple)):
                    raise LlmRouterConfigError(f"Surface {sname!r} fallbacks must be a list", code="invalid_fallbacks")
                clean_fbs: list[str] = []
                for fb in raw_fbs:
                    fb_name = str(fb or "").strip()
                    if not fb_name or fb_name == prof_ref:
                        continue
                    if fb_name not in doc["profiles"]:
                        raise LlmRouterConfigError(
                            f"Surface {sname!r} fallback references unknown profile {fb_name!r}",
                            code="unknown_profile",
                        )
                    if fb_name not in clean_fbs:
                        clean_fbs.append(fb_name)
                if len(clean_fbs) > MAX_FALLBACK_HOPS - 1:
                    raise LlmRouterConfigError(
                        f"Surface {sname!r} allows at most {MAX_FALLBACK_HOPS - 1} fallbacks ({MAX_FALLBACK_HOPS} total hops)",
                        code="too_many_fallbacks",
                    )
                doc["surfaces"][sname] = {"profile": prof_ref, "fallbacks": clean_fbs}

        if "caps" in payload:
            doc["caps"] = _normalize_caps(payload["caps"])

        # Re-validate all existing surfaces point to valid profiles
        for sname in TASK_SURFACES:
            scfg = doc["surfaces"].get(sname) or {"profile": "local_default", "fallbacks": []}
            if scfg.get("profile") not in doc["profiles"]:
                scfg["profile"] = "local_default"
            scfg["fallbacks"] = [fb for fb in (scfg.get("fallbacks") or []) if fb in doc["profiles"]][: MAX_FALLBACK_HOPS - 1]
            doc["surfaces"][sname] = scfg

        _write_json_0600(target, doc)

    return load_effective_models_config(primary_root)


# ---------------------------------------------------------------------------
# Per-Profile Circuit Breaker (3 failures -> 60s -> 180s -> 600s)
# ---------------------------------------------------------------------------

_CB_LOCK = threading.Lock()
_CIRCUIT_BREAKER_STATE: dict[str, dict[str, Any]] = {}


def reset_circuit_breakers() -> None:
    """Clear all in-process circuit breaker states (for tests & human reset)."""
    with _CB_LOCK:
        _CIRCUIT_BREAKER_STATE.clear()


def _cb_key(repo_root: Path, profile_name: str) -> str:
    return f"{repo_root}::{profile_name}"


def _is_circuit_closed(repo_root: Path, profile_name: str, *, now_ts: float) -> tuple[bool, float]:
    key = _cb_key(repo_root, profile_name)
    with _CB_LOCK:
        st = _CIRCUIT_BREAKER_STATE.get(key)
        if not st:
            return True, 0.0
        open_until = float(st.get("open_until") or 0.0)
        if open_until > now_ts:
            return False, round(open_until - now_ts, 2)
        return True, 0.0


def _record_circuit_success(repo_root: Path, profile_name: str) -> None:
    key = _cb_key(repo_root, profile_name)
    with _CB_LOCK:
        _CIRCUIT_BREAKER_STATE.pop(key, None)


def _record_circuit_failure(repo_root: Path, profile_name: str, *, now_ts: float) -> dict[str, Any]:
    key = _cb_key(repo_root, profile_name)
    with _CB_LOCK:
        st = _CIRCUIT_BREAKER_STATE.get(key) or {"failures": 0, "cooldown_level": 0, "open_until": 0.0}
        failures = int(st.get("failures") or 0) + 1
        level = int(st.get("cooldown_level") or 0)
        open_until = float(st.get("open_until") or 0.0)
        if failures >= CIRCUIT_BREAKER_THRESHOLD:
            idx = min(level, len(CIRCUIT_BREAKER_COOLDOWNS) - 1)
            cooldown = CIRCUIT_BREAKER_COOLDOWNS[idx]
            open_until = now_ts + float(cooldown)
            level = min(level + 1, len(CIRCUIT_BREAKER_COOLDOWNS) - 1)
            failures = 0
        new_st = {"failures": failures, "cooldown_level": level, "open_until": open_until}
        _CIRCUIT_BREAKER_STATE[key] = new_st
        return dict(new_st)


# ---------------------------------------------------------------------------
# Hard FinOps Caps & Deduplicated Owner Inbox Alerts
# ---------------------------------------------------------------------------


def _positive_float_or_none(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    try:
        num = float(val)
    except (TypeError, ValueError):
        return None
    if math.isfinite(num) and num > 0.0:
        return num
    return None


def _evaluate_effective_budget_caps(
    repo_root: Path,
    *,
    caps_cfg: Mapping[str, Any],
    card_uid: str = "",
    card_meta: Mapping[str, Any] | None = None,
    estimated_prompt_tokens: int = 0,
    requested_max_tokens: int | None = None,
    now_ts: float | None = None,
) -> dict[str, Any]:
    """Compute monotonic FinOps caps across ``models.json``, Policy Studio, autopilot reservations, and card limits."""
    reasons: list[str] = []
    daily_caps: list[float] = []
    router_daily = _positive_float_or_none(caps_cfg.get("max_usd_per_day"))
    if router_daily is not None:
        daily_caps.append(router_daily)
    # Zero explicitly means $0 budget (hard cap = 0.0)
    if caps_cfg.get("max_usd_per_day") == 0 or caps_cfg.get("max_usd_per_day") == 0.0:
        daily_caps.append(0.0)

    daily_spent = 0.0
    active_reserved = 0.0
    kill_switch_active = False

    try:
        import cns_device

        usage_24h = cns_device.summarize_rolling_24h_usage(repo_root, now_epoch=now_ts)
        daily_spent = float(usage_24h.get("cost_usd_24h") or 0.0)
        band = cns_device.get_current_budget_band(repo_root, spent_usd=daily_spent)
        kill_switch_active = bool(band.get("kill_switch_active", False))
        band_cap = _positive_float_or_none(band.get("cap_usd"))
        if band_cap is not None:
            daily_caps.append(band_cap)
        if bool(band.get("hard_cap_breached", False)):
            reasons.append(f"policy_studio_daily_cap_breached:{band.get('reason') or 'hard_cap_breached'}")
    except Exception:
        pass

    try:
        import cns_autopilot_kernel

        res_sum = cns_autopilot_kernel.get_budget_reservation_summary(repo_root, now_ts=now_ts)
        active_reserved = float(res_sum.get("active_reserved_usd") or 0.0)
        mp = cns_autopilot_kernel._effective_master_policy_dict()
        mp_ap = cns_autopilot_kernel._extract_master_autopilot_section(mp)
        for src in (mp_ap, mp.get("budget_pacing") if isinstance(mp, dict) else None, mp if isinstance(mp, dict) else None):
            if not isinstance(src, Mapping):
                continue
            for key in ("daily_cap_usd", "max_daily_cap_usd", "max_daily_cost_usd"):
                cand = _positive_float_or_none(src.get(key))
                if cand is not None:
                    daily_caps.append(cand)
    except Exception:
        pass

    if kill_switch_active:
        reasons.append("kill_switch_active")

    eff_daily_cap = min(daily_caps) if daily_caps else None
    eff_daily_used = round(daily_spent + active_reserved, 6)
    if eff_daily_cap is not None and eff_daily_used >= eff_daily_cap:
        reasons.append(
            f"daily_usd_cap_reached(used_plus_reserved=${eff_daily_used:.4f}>=cap=${eff_daily_cap:.4f})"
        )

    # Per-card cap
    card_caps: list[float] = []
    router_card_cap = _positive_float_or_none(caps_cfg.get("max_usd_per_card"))
    if router_card_cap is not None:
        card_caps.append(router_card_cap)
    if caps_cfg.get("max_usd_per_card") == 0 or caps_cfg.get("max_usd_per_card") == 0.0:
        card_caps.append(0.0)
    card_spent = 0.0
    if card_uid:
        try:
            import cns_device

            cb_raw = card_meta.get("budget") if isinstance(card_meta, Mapping) and isinstance(card_meta.get("budget"), dict) else None
            c_eval = cns_device.evaluate_card_budget(repo_root, card_uid, card_budget=cb_raw, now_epoch=now_ts)
            card_spent = float((c_eval.get("usage") or {}).get("cost_usd") or 0.0)
            lim_cost = _positive_float_or_none((c_eval.get("limits") or {}).get("max_cost_usd"))
            if lim_cost is not None:
                card_caps.append(lim_cost)
            if bool(c_eval.get("should_block", False)):
                reasons.append("card_budget_blocked")
        except Exception:
            pass
    eff_card_cap = min(card_caps) if card_caps else None
    if eff_card_cap is not None and card_spent >= eff_card_cap:
        reasons.append(f"card_usd_cap_reached(spent=${card_spent:.4f}>=cap=${eff_card_cap:.4f})")

    # Per-call token cap
    max_tokens_cap = caps_cfg.get("max_tokens_per_call")
    eff_tok_cap = int(max_tokens_cap) if isinstance(max_tokens_cap, int) and max_tokens_cap > 0 else DEFAULT_MAX_TOKENS_PER_CALL
    if requested_max_tokens is not None and requested_max_tokens > 0:
        eff_tok_cap = min(eff_tok_cap, int(requested_max_tokens))
    if estimated_prompt_tokens > eff_tok_cap:
        reasons.append(f"max_tokens_per_call_exceeded(prompt_est={estimated_prompt_tokens}>cap={eff_tok_cap})")

    return {
        "within_caps": len(reasons) == 0,
        "reasons": list(dict.fromkeys(reasons)),
        "effective_daily_cap_usd": eff_daily_cap,
        "daily_spent_usd": round(daily_spent, 6),
        "active_reserved_usd": round(active_reserved, 6),
        "effective_daily_used_usd": eff_daily_used,
        "effective_card_cap_usd": eff_card_cap,
        "card_spent_usd": round(card_spent, 6),
        "effective_max_tokens_per_call": eff_tok_cap,
        "kill_switch_active": kill_switch_active,
    }


def _select_alert_target_epic(epic_mod: Any, epics: Sequence[Any], card_uid: str = "") -> Any | None:
    """Deterministically pick the best epic for an Owner Inbox cap-breach alert.

    Preference order (OS-independent):
    1. Exact epic matching ``card_uid`` prefix (``<EPIC_NAME>/<CARD_ID>``).
    2. Active (non-completed/non-archived) non-starter epics (excluding ``EPIC_000_EOS``).
    3. Any active epic (including ``EPIC_000_EOS`` when no other active epic exists).
    4. Deterministic path-sorted fallback.
    """
    if not epics:
        return None
    want_epic = card_uid.split("/", 1)[0].strip() if "/" in card_uid else ""
    if want_epic:
        for ep in epics:
            if str(getattr(ep, "name", "") or "") == want_epic:
                return ep

    def _sort_key(ep: Any) -> tuple[int, int, str]:
        root_path = Path(getattr(ep, "root", ""))
        parts_upper = {p.upper() for p in root_path.parts}
        is_completed = 1 if ("COMPLETE" in parts_upper or "ARCHIVE" in parts_upper) else 0
        if not is_completed:
            try:
                epic_md = Path(getattr(ep, "eos", root_path / "_eos")) / "EPIC.md"
                if epic_md.is_file():
                    fm, _ = epic_mod.parse_frontmatter(epic_md.read_text(encoding="utf-8", errors="replace"))
                    st = str(fm.get("status") or "").strip().lower()
                    if st in ("complete", "completed", "archived", "done"):
                        is_completed = 1
            except Exception:
                pass
        ep_name = str(getattr(ep, "name", "") or root_path.name)
        is_starter = 1 if ep_name in ("EPIC_000_CNS", "EPIC_000_EOS") else 0
        return (is_completed, is_starter, str(root_path))

    return sorted(epics, key=_sort_key)[0]


def _emit_deduplicated_cap_breach_alert(
    repo_root: Path,
    *,
    surface: str,
    reasons: Sequence[str],
    card_uid: str = "",
) -> dict[str, Any] | None:
    """Emit a deduplicated ``[Model Router Cap Breach]`` Owner Inbox alert."""
    marker = "[Model Router Cap Breach]"
    msg = (
        f"{marker} Paid LLM calls on surface '{surface}' downgraded to $0 deterministic mode: "
        f"{'; '.join(str(r) for r in reasons)}."
    )
    alerts_path = repo_root / ".eos-local" / "models_alerts.json"
    alert_key = f"{surface}|{'|'.join(sorted(str(r) for r in reasons))}"

    # Check Owner Inbox first if an epic exists
    try:
        import epic as epic_mod

        epics = epic_mod._iter_repo_epics_for_board(repo_root)
        target_ep = _select_alert_target_epic(epic_mod, epics, card_uid=card_uid)
        if target_ep is not None:
            existing = epic_mod.load_effective_owner_inbox(target_ep, repo_root=repo_root)
            for item in existing:
                if (
                    str(item.get("status") or "").strip().lower() == "pending"
                    and marker in str(item.get("message") or "")
                    and surface in str(item.get("message") or "")
                ):
                    return item
            cid = card_uid.rsplit("/", 1)[-1] if "/" in card_uid else (card_uid or None)
            return epic_mod.append_owner_inbox(
                target_ep,
                message=msg,
                kind="decision",
                card_id=cid,
                author="eos-llm-router",
            )
    except Exception:
        pass

    # Fallback local dedup alert file when repo has no epics yet
    try:
        with models_lock(repo_root):
            existing_doc = _read_json_mapping_safe(alerts_path) if alerts_path.exists() else {"alerts": []}
            alerts = list(existing_doc.get("alerts") or [])
            for item in alerts:
                if isinstance(item, dict) and item.get("key") == alert_key and item.get("status") == "pending":
                    return item
            entry = {
                "key": alert_key,
                "status": "pending",
                "surface": surface,
                "message": msg,
                "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            }
            alerts.append(entry)
            _write_json_0600(alerts_path, {"version": 1, "alerts": alerts[-50:]})
            return entry
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Wire-Format Builders & Usage/Truncation Parsers
# ---------------------------------------------------------------------------


def _is_openai_reasoning_model(model: str) -> bool:
    bare = str(model or "").strip().rsplit("/", 1)[-1].lower()
    return bool(_REASONING_MODEL_RE.match(bare))


def _normalize_alternating_turns(
    turns: Sequence[Mapping[str, Any]],
    *,
    require_leading_user: bool = False,
) -> list[dict[str, str]]:
    normalized: list[dict[str, str]] = []
    for turn in turns:
        role = str(turn.get("role") or "").strip()
        content = str(turn.get("content") or "").strip()
        if role not in ("user", "assistant") or not content:
            continue
        if not normalized:
            if require_leading_user and role == "assistant":
                normalized.append({"role": "user", "content": "(continued conversation)"})
            normalized.append({"role": role, "content": content})
            continue
        if normalized[-1]["role"] == role:
            normalized[-1] = {"role": role, "content": f"{normalized[-1]['content']}\n\n{content}"}
        else:
            normalized.append({"role": role, "content": content})
    return normalized


def _extract_nonneg_int(val: Any) -> int:
    if isinstance(val, bool) or val is None:
        return 0
    try:
        n = int(val)
        return n if n > 0 else 0
    except (TypeError, ValueError):
        return 0


def _extract_nonneg_float(val: Any) -> float | None:
    if isinstance(val, bool) or val is None:
        return None
    try:
        n = float(val)
        return round(n, 8) if (math.isfinite(n) and n >= 0.0) else None
    except (TypeError, ValueError):
        return None


def _dispatch_provider_http(
    profile: Mapping[str, Any],
    *,
    system_prompt: str,
    turns: Sequence[Mapping[str, str]],
    max_tokens: int,
    temperature: float = 0.2,
    response_format_json: bool = False,
    timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
    resolve_dns: bool = True,
) -> dict[str, Any]:
    """Execute one HTTP request against OpenAI-compat, OpenRouter, Anthropic, or Gemini wire format."""
    provider = str(profile.get("provider") or "local").strip().lower()
    kind = str(profile.get("provider_kind") or PROVIDER_MAP.get(provider, {}).get("kind") or "openai_compat")
    model = str(profile.get("model") or "").strip()
    base_url = str(profile.get("base_url") or PROVIDER_MAP.get(provider, {}).get("default_base_url") or "").rstrip("/")
    env_var = str(profile.get("api_key_env") or PROVIDER_MAP.get(provider, {}).get("default_api_key_env") or "").strip()
    requires_key = bool(profile.get("requires_key", PROVIDER_MAP.get(provider, {}).get("requires_key", False)))
    api_key = os.environ.get(env_var, "").strip() if env_var else ""

    if requires_key and not api_key:
        return {
            "ok": False,
            "error_code": "missing_api_key",
            "error": f"Environment variable `{env_var}` is not set",
            "http_status": None,
            "circuit_eligible": False,
            "truncated": False,
        }
    if not base_url:
        return {
            "ok": False,
            "error_code": "missing_base_url",
            "error": "No base_url configured",
            "http_status": None,
            "circuit_eligible": False,
            "truncated": False,
        }

    eff_timeout = max(5, min(180, int(profile.get("timeout_seconds") or timeout_seconds)))
    eff_max_tok = max(64, min(int(profile.get("max_tokens") or max_tokens), max_tokens))

    if kind == "anthropic":
        messages = _normalize_alternating_turns(turns, require_leading_user=True)
        payload: dict[str, Any] = {
            "model": model,
            "system": system_prompt,
            "messages": messages,
            "max_tokens": min(eff_max_tok, 4096),
            "temperature": temperature,
        }
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": f"EOS/{CNS_VERSION}",
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
        }
        url = f"{base_url}/messages"
        data, http_status, err_code, err_msg = _send_http_json(
            url, payload, headers, provider="anthropic", timeout_seconds=eff_timeout, resolve_dns=resolve_dns
        )
        if data is None:
            circ = err_code == "transport_error" or http_status == 429 or (http_status is not None and 500 <= http_status < 600)
            return {
                "ok": False,
                "error_code": err_code,
                "error": f"Anthropic error ({err_msg})" if http_status else err_msg,
                "http_status": http_status,
                "circuit_eligible": circ,
                "truncated": False,
            }
        usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
        in_tok = _extract_nonneg_int(usage.get("input_tokens"))
        out_tok = _extract_nonneg_int(usage.get("output_tokens"))
        cache_tok = _extract_nonneg_int(usage.get("cache_read_input_tokens"))
        tot_tok = in_tok + out_tok + cache_tok
        stop_reason = str(data.get("stop_reason") or "").strip()
        if stop_reason.lower() in ("max_tokens", "length"):
            return {
                "ok": False,
                "error_code": "truncated_max_tokens",
                "error": f"Anthropic response truncated ({stop_reason})",
                "http_status": 200,
                "circuit_eligible": False,
                "truncated": True,
                "input_tokens": in_tok,
                "output_tokens": out_tok,
                "cache_read_tokens": cache_tok,
                "total_tokens": tot_tok,
                "explicit_cost_usd": None,
            }
        parts = [p.get("text", "") for p in (data.get("content") or []) if isinstance(p, dict) and p.get("type") == "text"]
        raw_text = "".join(parts).strip()
        if not raw_text:
            return {
                "ok": False,
                "error_code": "empty_response",
                "error": "Empty response from Anthropic",
                "http_status": 200,
                "circuit_eligible": False,
                "truncated": False,
            }
        return {
            "ok": True,
            "text": raw_text,
            "input_tokens": in_tok,
            "output_tokens": out_tok,
            "cache_read_tokens": cache_tok,
            "total_tokens": tot_tok,
            "explicit_cost_usd": None,
            "truncated": False,
        }

    if kind == "gemini":
        alt_turns = _normalize_alternating_turns(turns)
        contents = [
            {
                "role": "model" if t["role"] == "assistant" else "user",
                "parts": [{"text": t["content"]}],
            }
            for t in alt_turns
        ]
        gen_cfg: dict[str, Any] = {
            "maxOutputTokens": eff_max_tok,
            "temperature": temperature,
        }
        if response_format_json:
            gen_cfg["responseMimeType"] = "application/json"
        if _GEMINI_THINKING_MODEL_RE.search(model.lower()):
            gen_cfg["thinkingConfig"] = {"thinkingBudget": 2048}
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": contents,
            "generationConfig": gen_cfg,
        }
        quoted_model = urllib.parse.quote(model, safe="")
        url = f"{base_url}/models/{quoted_model}:generateContent"
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": f"EOS/{CNS_VERSION}",
            "x-goog-api-key": api_key,
        }
        data, http_status, err_code, err_msg = _send_http_json(
            url, payload, headers, provider="gemini", timeout_seconds=eff_timeout, resolve_dns=resolve_dns
        )
        if data is None:
            circ = err_code == "transport_error" or http_status == 429 or (http_status is not None and 500 <= http_status < 600)
            return {
                "ok": False,
                "error_code": err_code,
                "error": f"Gemini error ({err_msg})" if http_status else err_msg,
                "http_status": http_status,
                "circuit_eligible": circ,
                "truncated": False,
            }
        umeta = data.get("usageMetadata") if isinstance(data.get("usageMetadata"), dict) else {}
        in_tok = _extract_nonneg_int(umeta.get("promptTokenCount"))
        out_tok = _extract_nonneg_int(umeta.get("candidatesTokenCount"))
        cache_tok = _extract_nonneg_int(umeta.get("cachedContentTokenCount"))
        tot_tok = _extract_nonneg_int(umeta.get("totalTokenCount")) or (in_tok + out_tok + cache_tok)
        candidates = data.get("candidates") or []
        if not candidates or not isinstance(candidates[0], dict):
            return {
                "ok": False,
                "error_code": "empty_response",
                "error": "No candidates returned by Gemini",
                "http_status": 200,
                "circuit_eligible": False,
                "truncated": False,
            }
        cand = candidates[0]
        finish_reason = str(cand.get("finishReason") or "").strip()
        if finish_reason.upper() in ("MAX_TOKENS", "LENGTH"):
            return {
                "ok": False,
                "error_code": "truncated_max_tokens",
                "error": f"Gemini response truncated ({finish_reason})",
                "http_status": 200,
                "circuit_eligible": False,
                "truncated": True,
                "input_tokens": in_tok,
                "output_tokens": out_tok,
                "cache_read_tokens": cache_tok,
                "total_tokens": tot_tok,
                "explicit_cost_usd": None,
            }
        raw_text = "".join(p.get("text", "") for p in ((cand.get("content") or {}).get("parts") or []) if isinstance(p, dict))
        if not raw_text.strip():
            return {
                "ok": False,
                "error_code": "empty_response",
                "error": "Empty response from Gemini",
                "http_status": 200,
                "circuit_eligible": False,
                "truncated": False,
            }
        return {
            "ok": True,
            "text": raw_text,
            "input_tokens": in_tok,
            "output_tokens": out_tok,
            "cache_read_tokens": cache_tok,
            "total_tokens": tot_tok,
            "explicit_cost_usd": None,
            "truncated": False,
        }

    # OpenAI-compatible (Ollama, LM Studio, OpenRouter, OpenAI, DeepSeek, xAI, Groq, Mistral, custom)
    messages: list[dict[str, str]] = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    for t in turns:
        role = str(t.get("role") or "").strip()
        content = str(t.get("content") or "")
        if role in ("system", "user", "assistant") and content:
            messages.append({"role": role, "content": content})

    payload = {
        "model": model,
        "messages": messages,
    }
    if _is_openai_reasoning_model(model):
        payload["max_completion_tokens"] = min(eff_max_tok, 8192)
    else:
        payload["temperature"] = temperature
        payload["max_tokens"] = min(eff_max_tok, 4096)

    if response_format_json and provider in ("openrouter", "openai") and not _is_openai_reasoning_model(model):
        payload["response_format"] = {"type": "json_object"}

    if provider == "openrouter" and str(profile.get("data_collection") or "").strip().lower() == "deny":
        payload["provider"] = {"data_collection": "deny"}

    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": f"EOS/{CNS_VERSION}",
    }
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    if provider == "openrouter":
        headers["HTTP-Referer"] = "http://127.0.0.1"
        headers["X-Title"] = "EOS"

    url = f"{base_url}/chat/completions"
    data, http_status, err_code, err_msg = _send_http_json(
        url, payload, headers, provider=provider, timeout_seconds=eff_timeout, resolve_dns=resolve_dns
    )
    if data is None:
        circ = err_code == "transport_error" or http_status == 429 or (http_status is not None and 500 <= http_status < 600)
        return {
            "ok": False,
            "error_code": err_code,
            "error": f"{provider or 'provider'} error ({err_msg})" if http_status else err_msg,
            "http_status": http_status,
            "circuit_eligible": circ,
            "truncated": False,
        }

    usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
    in_tok = _extract_nonneg_int(usage.get("prompt_tokens") or usage.get("input_tokens"))
    out_tok = _extract_nonneg_int(usage.get("completion_tokens") or usage.get("output_tokens"))
    prompt_details = usage.get("prompt_tokens_details") if isinstance(usage.get("prompt_tokens_details"), dict) else {}
    cache_tok = _extract_nonneg_int(prompt_details.get("cached_tokens") or usage.get("cache_read_tokens"))
    tot_tok = _extract_nonneg_int(usage.get("total_tokens")) or (in_tok + out_tok + cache_tok)
    explicit_cost = _extract_nonneg_float(usage.get("cost"))
    if explicit_cost is None:
        explicit_cost = _extract_nonneg_float(usage.get("total_cost"))

    choices = data.get("choices") or []
    if not choices or not isinstance(choices[0], dict):
        return {
            "ok": False,
            "error_code": "empty_response",
            "error": f"Empty response from {provider}",
            "http_status": 200,
            "circuit_eligible": False,
            "truncated": False,
        }
    finish_reason = str(choices[0].get("finish_reason") or "").strip()
    if finish_reason.lower() in ("length", "max_tokens"):
        return {
            "ok": False,
            "error_code": "truncated_max_tokens",
            "error": f"Response truncated ({finish_reason}) from {provider}",
            "http_status": 200,
            "circuit_eligible": False,
            "truncated": True,
            "input_tokens": in_tok,
            "output_tokens": out_tok,
            "cache_read_tokens": cache_tok,
            "total_tokens": tot_tok,
            "explicit_cost_usd": explicit_cost,
        }
    content = (choices[0].get("message") or {}).get("content")
    if not isinstance(content, str) or not content.strip():
        return {
            "ok": False,
            "error_code": "empty_response",
            "error": f"No text returned by {provider}",
            "http_status": 200,
            "circuit_eligible": False,
            "truncated": False,
        }
    return {
        "ok": True,
        "text": content,
        "input_tokens": in_tok,
        "output_tokens": out_tok,
        "cache_read_tokens": cache_tok,
        "total_tokens": tot_tok,
        "explicit_cost_usd": explicit_cost,
        "truncated": False,
    }


# ---------------------------------------------------------------------------
# Public Routing, FinOps Recording, Connection Test & Status Helpers
# ---------------------------------------------------------------------------


def _record_router_finops_usage(
    repo_root: Path,
    *,
    surface: str,
    profile: Mapping[str, Any],
    call_out: Mapping[str, Any],
    card_uid: str = "",
    actor: str = "",
    stage: str = "",
    session_id: str = "",
    wall_seconds: float = 0.0,
    now_ts: float | None = None,
) -> tuple[float, str, bool]:
    in_tok = int(call_out.get("input_tokens") or 0)
    out_tok = int(call_out.get("output_tokens") or 0)
    cache_tok = int(call_out.get("cache_read_tokens") or 0)
    tot_tok = int(call_out.get("total_tokens") or (in_tok + out_tok + cache_tok))
    provider = str(profile.get("provider") or "local")
    model = str(profile.get("model") or "")
    family = resolve_model_family(model, provider=provider)
    explicit_cost = call_out.get("explicit_cost_usd")

    if provider == "local" or profile.get("cost_tier") == "zero":
        cost_usd = 0.0
        cost_source = "explicit"
    elif explicit_cost is not None:
        cost_usd = float(explicit_cost)
        cost_source = "explicit"
    else:
        try:
            import cns_finops

            est = cns_finops.estimate_event_cost(
                repo_root,
                model=model,
                tool=provider,
                input_tokens=in_tok,
                output_tokens=out_tok,
                cache_read_tokens=cache_tok,
                total_tokens=tot_tok,
                now_epoch=now_ts,
            )
            cost_usd = float(est.get("cost_usd") or 0.0)
            cost_source = str(est.get("cost_source") or "unattributed")
        except Exception:
            cost_usd = 0.0
            cost_source = "unattributed"

    try:
        import cns_device

        cns_device.record_usage_event(
            repo_root,
            kind="llm_call",
            card_uid=card_uid,
            tokens=tot_tok,
            input_tokens=in_tok,
            output_tokens=out_tok,
            cache_read_tokens=cache_tok,
            cost_usd=cost_usd,
            cost_source=cost_source,
            actor=actor or "eos-llm-router",
            tool=f"cns_llm_router:{surface}",
            model=model,
            model_family=family,
            runner=provider,
            wall_seconds=max(0.0, float(wall_seconds)),
            stage=stage or surface,
            session_id=session_id,
            now_epoch=now_ts,
        )
        return round(cost_usd, 8), cost_source, True
    except Exception:
        return round(cost_usd, 8), cost_source, False


def route_llm_call(
    repo_root: Path | str,
    *,
    surface: str,
    prompt: str = "",
    system_prompt: str = "",
    turns: Sequence[Mapping[str, str]] | None = None,
    card_meta: Mapping[str, Any] | None = None,
    card_uid: str = "",
    is_quarantined: bool = False,
    writer_model: str = "",
    writer_model_family: str = "",
    profile_override: str | None = None,
    max_tokens: int | None = None,
    temperature: float = 0.2,
    response_format_json: bool = False,
    timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
    session_id: str = "",
    actor: str = "",
    stage: str = "",
    dry_run: bool = False,
    resolve_dns: bool = True,
    now_ts: float | None = None,
) -> LlmResult:
    """Route one LLM call across ordered fallback hops with FinOps caps & safety gates."""
    eff_surface = str(surface or "").strip()
    if eff_surface == "companion_node":
        return LlmResult(
            ok=False,
            status="companion_node_reserved_v1100",
            error="companion_node surface is reserved for EOS v1.10.0",
            surface=eff_surface,
            gate_decision="downgrade_zero_cost_unconfigured",
            downgraded_to_zero_cost=True,
        )
    if eff_surface not in TASK_SURFACES:
        raise LlmRouterConfigError(f"Unknown task surface {eff_surface!r}", code="invalid_surface")

    primary_root = _resolve_primary_repo_root(repo_root)
    eff_now = float(now_ts) if now_ts is not None else time.time()

    cfg = load_effective_models_config(
        primary_root,
        surface=eff_surface,
        card_meta=card_meta,
        is_quarantined=is_quarantined,
    )
    profiles = cfg["profiles"]
    card_ov = cfg["card_override"]

    # Enforce untrusted/disallowed card model_profile override via pure 256-state gate
    if card_ov["requested"] and not card_ov["allowed"]:
        gate_dec = evaluate_model_routing_budget_gate(
            provider_configured=True,
            is_paid_provider=True,
            within_budget_caps=True,
            card_override_allowed=False,
            verifier_family_ok=True,
            fallback_tier_allowed=True,
            circuit_breaker_closed=True,
            not_truncated_max_tokens=True,
        )
        return LlmResult(
            ok=False,
            status="deny_untrusted_card_override",
            error=f"Card model_profile override denied ({card_ov['reason']})",
            surface=eff_surface,
            gate_decision=gate_dec,
            profile=card_ov["profile"] or "local_default",
        )

    surface_cfg = cfg["surfaces"].get(eff_surface) or {"profile": "local_default", "fallbacks": []}
    primary_name = str(profile_override or cfg["selected_profile"] or "local_default").strip()
    if primary_name not in profiles:
        primary_name = "local_default"

    human_fallbacks = [fb for fb in (surface_cfg.get("fallbacks") or []) if fb in profiles and fb != primary_name]
    if profile_override and profile_override != surface_cfg.get("profile"):
        # Explicit caller override uses primary only unless surface fallbacks apply
        hop_names = [primary_name, *human_fallbacks][:MAX_FALLBACK_HOPS]
    else:
        hop_names = [primary_name, *human_fallbacks][:MAX_FALLBACK_HOPS]

    primary_prof = profiles[primary_name]
    primary_tier = str(primary_prof.get("cost_tier") or "zero")

    eff_turns: list[dict[str, str]] = []
    if turns:
        for t in turns:
            eff_turns.append({"role": str(t.get("role") or "user"), "content": str(t.get("content") or "")})
    if prompt:
        eff_turns.append({"role": "user", "content": str(prompt)})
    prompt_chars = len(system_prompt) + sum(len(t["content"]) for t in eff_turns)
    est_prompt_tokens = max(1, (prompt_chars + 3) // 4) if prompt_chars else 0

    budget_eval = _evaluate_effective_budget_caps(
        primary_root,
        caps_cfg=cfg["caps"],
        card_uid=card_uid,
        card_meta=card_meta,
        estimated_prompt_tokens=est_prompt_tokens,
        requested_max_tokens=max_tokens,
        now_ts=eff_now,
    )
    within_budget_caps = bool(budget_eval["within_caps"])
    allow_escalation = bool(cfg.get("allow_fallback_cost_escalation", False))
    writer_fam = resolve_model_family(writer_model_family or writer_model)

    hops_attempted: list[dict[str, Any]] = []
    last_error = ""
    last_status = "no_configured_provider"
    last_gate = "downgrade_zero_cost_unconfigured"

    for hop_idx, hop_name in enumerate(hop_names):
        prof = profiles[hop_name]
        provider = str(prof.get("provider") or "local").strip().lower()
        model = str(prof.get("model") or "eos-local").strip()
        hop_tier = str(prof.get("cost_tier") or "zero")
        hop_fam = resolve_model_family(model, provider=provider)
        is_configured = bool(prof.get("enabled", True)) and provider != "local"
        is_paid = provider != "local" and hop_tier != "zero"

        # Verifier family check on EVERY hop (primary + fallbacks)
        verifier_ok = True
        if eff_surface == "cross_model_verifier":
            verifier_ok = (
                writer_fam != "unknown"
                and hop_fam != "unknown"
                and hop_fam != writer_fam
            )

        # Anti-escalation check on fallback hops
        fallback_tier_ok = True
        if hop_idx > 0 and COST_TIER_RANK.get(hop_tier, 2) > COST_TIER_RANK.get(primary_tier, 0):
            fallback_tier_ok = bool(
                (hop_name in human_fallbacks) and allow_escalation and within_budget_caps
            )

        circuit_closed, retry_after_s = _is_circuit_closed(primary_root, hop_name, now_ts=eff_now)

        pre_gate = evaluate_model_routing_budget_gate(
            provider_configured=is_configured,
            is_paid_provider=is_paid,
            within_budget_caps=within_budget_caps,
            card_override_allowed=True,
            verifier_family_ok=verifier_ok,
            fallback_tier_allowed=fallback_tier_ok,
            circuit_breaker_closed=circuit_closed,
            not_truncated_max_tokens=True,
        )

        # Built-in $0 local provider (no HTTP call)
        if pre_gate == "downgrade_zero_cost_unconfigured" and provider == "local" and verifier_ok and fallback_tier_ok:
            hops_attempted.append({"profile": hop_name, "provider": "local", "model": model, "status": "local_deterministic"})
            return LlmResult(
                ok=True,
                text="",
                status="local_deterministic",
                provider="local",
                model=model,
                profile=hop_name,
                model_family=hop_fam,
                cost_tier="zero",
                surface=eff_surface,
                gate_decision="allow_zero_cost_call",
                downgraded_to_zero_cost=(hop_idx > 0 or not within_budget_caps),
                hops_attempted=hops_attempted,
            )

        if pre_gate not in ("allow_paid_call", "allow_zero_cost_call"):
            reason_msg = pre_gate
            if pre_gate == "downgrade_zero_cost_cap_breach":
                _emit_deduplicated_cap_breach_alert(
                    primary_root,
                    surface=eff_surface,
                    reasons=budget_eval["reasons"],
                    card_uid=card_uid,
                )
                reason_msg = f"cap_breach:{';'.join(budget_eval['reasons'])}"
            elif pre_gate == "deny_circuit_open":
                reason_msg = f"circuit_open({retry_after_s}s)"
            elif pre_gate == "deny_verifier_same_family":
                reason_msg = f"verifier_family_denied(writer={writer_fam},verifier={hop_fam})"
            elif pre_gate == "deny_unapproved_fallback_escalation":
                reason_msg = f"unapproved_escalation({primary_tier}->{hop_tier})"

            hops_attempted.append(
                {
                    "profile": hop_name,
                    "provider": provider,
                    "model": model,
                    "cost_tier": hop_tier,
                    "model_family": hop_fam,
                    "status": pre_gate,
                    "reason": reason_msg,
                }
            )
            last_error = reason_msg
            last_status = pre_gate
            last_gate = pre_gate
            continue

        if dry_run:
            hops_attempted.append(
                {
                    "profile": hop_name,
                    "provider": provider,
                    "model": model,
                    "cost_tier": hop_tier,
                    "model_family": hop_fam,
                    "status": "dry_run_allowed",
                }
            )
            return LlmResult(
                ok=True,
                text="",
                status="dry_run",
                provider=provider,
                model=model,
                profile=hop_name,
                model_family=hop_fam,
                cost_tier=hop_tier,
                surface=eff_surface,
                gate_decision=pre_gate,
                hops_attempted=hops_attempted,
            )

        t0 = time.monotonic()
        call_out = _dispatch_provider_http(
            prof,
            system_prompt=system_prompt,
            turns=eff_turns,
            max_tokens=budget_eval["effective_max_tokens_per_call"],
            temperature=temperature,
            response_format_json=response_format_json,
            timeout_seconds=timeout_seconds,
            resolve_dns=resolve_dns,
        )
        elapsed_s = max(0.0, time.monotonic() - t0)
        latency_ms = int(round(elapsed_s * 1000))

        # MAX_TOKENS fail-loud: NEVER mask, NEVER parse partial output, NEVER silently continue!
        if call_out.get("truncated"):
            trunc_gate = evaluate_model_routing_budget_gate(
                provider_configured=is_configured,
                is_paid_provider=is_paid,
                within_budget_caps=within_budget_caps,
                card_override_allowed=True,
                verifier_family_ok=verifier_ok,
                fallback_tier_allowed=fallback_tier_ok,
                circuit_breaker_closed=circuit_closed,
                not_truncated_max_tokens=False,
            )
            cost_usd, cost_src, recorded = _record_router_finops_usage(
                primary_root,
                surface=eff_surface,
                profile=prof,
                call_out=call_out,
                card_uid=card_uid,
                actor=actor,
                stage=stage,
                session_id=session_id,
                wall_seconds=elapsed_s,
                now_ts=eff_now,
            )
            hops_attempted.append(
                {
                    "profile": hop_name,
                    "provider": provider,
                    "model": model,
                    "status": "truncated_max_tokens",
                    "error": call_out.get("error") or "MAX_TOKENS",
                    "latency_ms": latency_ms,
                }
            )
            return LlmResult(
                ok=False,
                text="",
                status="truncated_max_tokens",
                error=str(call_out.get("error") or "Response truncated (MAX_TOKENS)"),
                provider=provider,
                model=model,
                profile=hop_name,
                model_family=hop_fam,
                cost_tier=hop_tier,
                surface=eff_surface,
                gate_decision=trunc_gate,
                truncated=True,
                input_tokens=int(call_out.get("input_tokens") or 0),
                output_tokens=int(call_out.get("output_tokens") or 0),
                cache_read_tokens=int(call_out.get("cache_read_tokens") or 0),
                total_tokens=int(call_out.get("total_tokens") or 0),
                cost_usd=cost_usd,
                cost_source=cost_src,
                latency_ms=latency_ms,
                hops_attempted=hops_attempted,
                usage_recorded=recorded,
            )

        if call_out.get("ok"):
            _record_circuit_success(primary_root, hop_name)
            cost_usd, cost_src, recorded = _record_router_finops_usage(
                primary_root,
                surface=eff_surface,
                profile=prof,
                call_out=call_out,
                card_uid=card_uid,
                actor=actor,
                stage=stage,
                session_id=session_id,
                wall_seconds=elapsed_s,
                now_ts=eff_now,
            )
            hops_attempted.append(
                {
                    "profile": hop_name,
                    "provider": provider,
                    "model": model,
                    "status": "ok",
                    "latency_ms": latency_ms,
                }
            )
            return LlmResult(
                ok=True,
                text=str(call_out.get("text") or ""),
                status="ok",
                provider=provider,
                model=model,
                profile=hop_name,
                model_family=hop_fam,
                cost_tier=hop_tier,
                surface=eff_surface,
                gate_decision=pre_gate,
                downgraded_to_zero_cost=(not is_paid and hop_idx > 0),
                input_tokens=int(call_out.get("input_tokens") or 0),
                output_tokens=int(call_out.get("output_tokens") or 0),
                cache_read_tokens=int(call_out.get("cache_read_tokens") or 0),
                total_tokens=int(call_out.get("total_tokens") or 0),
                cost_usd=cost_usd,
                cost_source=cost_src,
                latency_ms=latency_ms,
                hops_attempted=hops_attempted,
                usage_recorded=recorded,
            )

        # Call failed
        if call_out.get("circuit_eligible"):
            _record_circuit_failure(primary_root, hop_name, now_ts=eff_now)
        err_msg = str(call_out.get("error") or "Provider call failed")
        err_code = str(call_out.get("error_code") or "provider_error")
        hops_attempted.append(
            {
                "profile": hop_name,
                "provider": provider,
                "model": model,
                "status": err_code,
                "error": err_msg,
                "latency_ms": latency_ms,
            }
        )
        last_error = err_msg
        last_status = err_code
        last_gate = pre_gate

    return LlmResult(
        ok=False,
        text="",
        status=last_status,
        error=last_error,
        provider=str(primary_prof.get("provider") or "local"),
        model=str(primary_prof.get("model") or "eos-local"),
        profile=primary_name,
        model_family=resolve_model_family(primary_prof.get("model"), provider=primary_prof.get("provider", "")),
        cost_tier=primary_tier,
        surface=eff_surface,
        gate_decision=last_gate,
        downgraded_to_zero_cost=(last_gate == "downgrade_zero_cost_cap_breach"),
        hops_attempted=hops_attempted,
    )


def test_model_connection(
    repo_root: Path | str,
    *,
    profile_name: str | None = None,
    profile_config: Mapping[str, Any] | None = None,
    surface: str | None = None,
    timeout_seconds: int = 12,
    resolve_dns: bool = True,
) -> dict[str, Any]:
    """Run a 1-click connection/SSRF/auth check for a profile without echoing raw secrets."""
    primary_root = _resolve_primary_repo_root(repo_root)
    if profile_config is not None:
        prof = sanitize_profile(profile_name or "preview", profile_config, resolve_dns=False)
    else:
        cfg = load_effective_models_config(primary_root, surface=surface)
        target_name = str(profile_name or cfg["selected_profile"] or "local_default").strip()
        if target_name not in cfg["profiles"]:
            return {
                "ok": False,
                "profile": target_name,
                "provider": "",
                "model": "",
                "status": "unknown_profile",
                "error": f"Unknown model profile {target_name!r}",
                "latency_ms": 0,
            }
        prof = cfg["profiles"][target_name]

    provider = prof["provider"]
    model = prof["model"]
    if provider == "local":
        return {
            "ok": True,
            "profile": prof["name"],
            "provider": "local",
            "model": "eos-local",
            "cost_tier": "zero",
            "model_family": "unknown",
            "api_key_present": True,
            "status": "ok",
            "error": "",
            "latency_ms": 0,
        }

    t0 = time.monotonic()
    out = _dispatch_provider_http(
        prof,
        system_prompt="Reply with OK.",
        turns=[{"role": "user", "content": "ping"}],
        max_tokens=64,
        temperature=0.0,
        response_format_json=False,
        timeout_seconds=timeout_seconds,
        resolve_dns=resolve_dns,
    )
    latency_ms = int(round(max(0.0, time.monotonic() - t0) * 1000))
    return {
        "ok": bool(out.get("ok")),
        "profile": prof["name"],
        "provider": provider,
        "model": model,
        "cost_tier": prof["cost_tier"],
        "model_family": prof["model_family"],
        "api_key_env": prof["api_key_env"],
        "api_key_present": prof["api_key_present"],
        "status": "ok" if out.get("ok") else str(out.get("error_code") or "error"),
        "error": "" if out.get("ok") else str(out.get("error") or "Connection test failed"),
        "latency_ms": latency_ms,
    }


def summarize_models_status(
    repo_root: Path | str,
    *,
    surface: str | None = None,
) -> dict[str, Any]:
    """Return read-only model-routing, surface, cap, and circuit-breaker status (zero raw secrets)."""
    primary_root = _resolve_primary_repo_root(repo_root)
    cfg = load_effective_models_config(primary_root, surface=surface)
    budget_eval = _evaluate_effective_budget_caps(primary_root, caps_cfg=cfg["caps"])
    now_ts = time.time()

    safe_profiles: dict[str, dict[str, Any]] = {}
    for pname, pcfg in cfg["profiles"].items():
        closed, retry_after = _is_circuit_closed(primary_root, pname, now_ts=now_ts)
        safe_profiles[pname] = {
            "name": pcfg["name"],
            "provider": pcfg["provider"],
            "provider_label": pcfg["provider_label"],
            "provider_kind": pcfg["provider_kind"],
            "model": pcfg["model"],
            "base_url": pcfg["base_url"],
            "api_key_env": pcfg["api_key_env"],
            "requires_key": pcfg["requires_key"],
            "api_key_present": pcfg["api_key_present"],
            "cost_tier": pcfg["cost_tier"],
            "allow_card_override": pcfg["allow_card_override"],
            "data_collection": pcfg["data_collection"],
            "model_family": pcfg["model_family"],
            "enabled": pcfg["enabled"],
            "circuit_closed": closed,
            "circuit_retry_after_seconds": retry_after,
        }

    return {
        "ok": True,
        "repo_root": str(primary_root),
        "models_config_path": cfg["models_config_path"],
        "models_config_exists": Path(cfg["models_config_path"]).is_file(),
        "source": cfg["source"],
        "active_preset": cfg["active_preset"],
        "allow_fallback_cost_escalation": cfg["allow_fallback_cost_escalation"],
        "task_surfaces": list(TASK_SURFACES),
        "reserved_surfaces": list(RESERVED_TASK_SURFACES),
        "surfaces": cfg["surfaces"],
        "profiles": safe_profiles,
        "caps": cfg["caps"],
        "budget": budget_eval,
        "selected_surface": cfg["selected_surface"],
        "selected_profile": cfg["selected_profile"],
    }


# ---------------------------------------------------------------------------
# Opt-In Parent-Process Loopback Token-Isolated LLM Proxy (D-20261213-05)
# ---------------------------------------------------------------------------

_PROXY_STRIP_REQ_HEADERS: frozenset[str] = frozenset(
    {
        "authorization",
        "x-api-key",
        "x-cns-run-token",
        "x-goog-api-key",
        "host",
        "content-length",
        "connection",
        "accept-encoding",
        "transfer-encoding",
    }
)
_PROXY_SAFE_FWD_HEADERS: frozenset[str] = frozenset(
    {
        "content-type",
        "accept",
        "anthropic-version",
        "anthropic-beta",
        "openai-beta",
        "openai-organization",
        "openai-project",
    }
)


def _extract_proxy_auth_token(headers: Mapping[str, str]) -> str:
    """Extract ephemeral ``CNS_RUN_TOKEN`` from Authorization Bearer, x-api-key, or x-cns-run-token."""
    for hkey, hval in headers.items():
        low = str(hkey).lower()
        if low == "authorization":
            raw = str(hval or "").strip()
            if raw.lower().startswith("bearer "):
                return raw[7:].strip()
            if raw:
                return raw
    for target_hdr in ("x-cns-run-token", "x-api-key"):
        for hkey, hval in headers.items():
            if str(hkey).lower() == target_hdr:
                val = str(hval or "").strip()
                if val:
                    return val
    return ""


def _extract_proxy_response_usage(raw_bytes: bytes, *, model: str = "", provider: str = "") -> tuple[int, float]:
    """Parse ``(total_tokens, cost_usd)`` from an upstream JSON response (0 on non-JSON/missing)."""
    if not raw_bytes:
        return 0, 0.0
    try:
        data = json.loads(raw_bytes.decode("utf-8", errors="replace"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return 0, 0.0
    if not isinstance(data, dict):
        return 0, 0.0

    usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
    in_tok = _extract_nonneg_int(usage.get("prompt_tokens") or usage.get("input_tokens"))
    out_tok = _extract_nonneg_int(usage.get("completion_tokens") or usage.get("output_tokens"))
    tot_tok = _extract_nonneg_int(usage.get("total_tokens")) or (in_tok + out_tok)

    explicit_cost: float | None = None
    for container in (usage, data):
        if not isinstance(container, dict):
            continue
        for ckey in ("total_cost_usd", "cost_usd", "cost"):
            cand = _extract_nonneg_float(container.get(ckey))
            if cand is not None:
                explicit_cost = cand
                break
        if explicit_cost is not None:
            break

    if explicit_cost is not None:
        return tot_tok, float(explicit_cost)

    if tot_tok <= 0:
        return 0, 0.0

    # Conservative fallback estimate when upstream omits explicit USD cost
    try:
        import cns_finops

        est = cns_finops.estimate_event_cost(
            None,
            model=model or str(data.get("model") or ""),
            tool=provider or "openai",
            input_tokens=in_tok,
            output_tokens=out_tok,
            total_tokens=tot_tok,
        )
        est_cost = _extract_nonneg_float(est.get("cost_usd"))
        if est_cost is not None and est_cost > 0.0:
            return tot_tok, float(est_cost)
    except Exception:
        pass
    # Minimal per-token floor ($1 / 1M tokens) when pricing table has no entry
    return tot_tok, round(tot_tok * 1e-6, 8)


class LoopbackLlmProxy:
    """Short-lived parent-process loopback HTTP proxy (`127.0.0.1:0`) with ``CNS_RUN_TOKEN`` isolation.

    Child workers receive ONLY ``OPENAI_BASE_URL`` / ``ANTHROPIC_BASE_URL`` pointing to
    ``127.0.0.1:<port>`` and a non-secret ephemeral ``CNS_RUN_TOKEN``. Real vendor API keys
    remain strictly inside the parent process and are injected only on outbound upstream calls.
    """

    def __init__(
        self,
        *,
        run_token: str | None = None,
        upstream_base_url: str | None = None,
        upstream_api_key_env: str | None = None,
        upstream_api_key: str | None = None,
        provider: str = "openai",
        budget_cap_usd: float | None = None,
        max_tokens: int | None = DEFAULT_MAX_TOKENS_PER_CALL,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
        allow_loopback_upstream: bool = False,
        resolve_dns: bool = True,
    ) -> None:
        clean_tok = str(run_token or "").strip()
        if not clean_tok:
            clean_tok = secrets.token_hex(24)
        self.run_token = clean_tok
        self.provider = str(provider or "openai").strip().lower()
        prov_meta = PROVIDER_MAP.get(self.provider, {})
        raw_base = str(upstream_base_url or prov_meta.get("default_base_url") or "").strip()
        if not raw_base:
            raise LlmRouterConfigError(
                f"LoopbackLlmProxy requires an upstream_base_url (provider={self.provider!r})",
                code="missing_base_url",
            )
        self.upstream_base_url = validate_outbound_llm_url(
            raw_base,
            provider=self.provider,
            allow_loopback_http=bool(allow_loopback_upstream),
            resolve_dns=resolve_dns,
        )
        parsed_up = urllib.parse.urlsplit(self.upstream_base_url)
        self._upstream_is_loopback = (parsed_up.hostname or "").strip().lower() in LOOPBACK_HOSTS
        self.upstream_api_key_env = str(
            upstream_api_key_env if upstream_api_key_env is not None else (prov_meta.get("default_api_key_env") or "")
        ).strip()
        if upstream_api_key is not None:
            self._upstream_api_key = str(upstream_api_key).strip()
        elif self.upstream_api_key_env:
            self._upstream_api_key = os.environ.get(self.upstream_api_key_env, "").strip()
        else:
            self._upstream_api_key = ""

        if budget_cap_usd is not None:
            if isinstance(budget_cap_usd, bool) or not math.isfinite(float(budget_cap_usd)) or float(budget_cap_usd) < 0.0:
                raise LlmRouterConfigError(f"Invalid budget_cap_usd {budget_cap_usd!r}", code="invalid_budget_cap")
            self.budget_cap_usd: float | None = float(budget_cap_usd)
        else:
            self.budget_cap_usd = None

        if max_tokens is not None:
            if isinstance(max_tokens, bool) or not isinstance(max_tokens, int) or max_tokens < 1:
                raise LlmRouterConfigError(f"Invalid max_tokens ceiling {max_tokens!r}", code="invalid_max_tokens")
            self.max_tokens: int | None = int(max_tokens)
        else:
            self.max_tokens = None

        self.timeout_seconds = max(1.0, min(300.0, float(timeout_seconds)))
        self._lock = threading.Lock()
        self._spent_usd = 0.0
        self._request_count = 0
        self._rejected_count = 0
        self._total_tokens = 0
        self._server: http.server.ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self._port = 0

    @property
    def port(self) -> int:
        return self._port

    @property
    def base_url(self) -> str:
        if self._port <= 0:
            raise LlmRouterError("LoopbackLlmProxy is not started", code="proxy_not_started")
        return f"http://127.0.0.1:{self._port}/v1"

    @property
    def anthropic_base_url(self) -> str:
        if self._port <= 0:
            raise LlmRouterError("LoopbackLlmProxy is not started", code="proxy_not_started")
        return f"http://127.0.0.1:{self._port}"

    @property
    def spent_usd(self) -> float:
        with self._lock:
            return round(self._spent_usd, 8)

    @property
    def request_count(self) -> int:
        with self._lock:
            return self._request_count

    @property
    def rejected_count(self) -> int:
        with self._lock:
            return self._rejected_count

    @property
    def total_tokens(self) -> int:
        with self._lock:
            return self._total_tokens

    def record_spend(self, usd: float) -> float:
        """Manually attribute USD spend against the proxy's budget ceiling."""
        val = float(usd)
        if not math.isfinite(val) or val < 0.0:
            raise LlmRouterConfigError(f"Invalid spend delta {usd!r}", code="invalid_spend")
        with self._lock:
            self._spent_usd = round(self._spent_usd + val, 8)
            return self._spent_usd

    def stats(self) -> dict[str, Any]:
        with self._lock:
            return {
                "active": self._server is not None,
                "port": self._port,
                "provider": self.provider,
                "budget_cap_usd": self.budget_cap_usd,
                "max_tokens": self.max_tokens,
                "spent_usd": round(self._spent_usd, 8),
                "request_count": self._request_count,
                "rejected_count": self._rejected_count,
                "total_tokens": self._total_tokens,
            }

    def child_env_overrides(self) -> dict[str, str]:
        """Return safe non-secret child env overrides pointing at the loopback proxy."""
        return {
            "OPENAI_BASE_URL": self.base_url,
            "OPENAI_API_BASE": self.base_url,
            "ANTHROPIC_BASE_URL": self.anthropic_base_url,
            "CNS_LLM_PROXY_URL": self.base_url,
            "CNS_RUN_TOKEN": self.run_token,
            "NO_PROXY": "127.0.0.1,localhost",
        }

    def _build_upstream_url(self, raw_request_path: str) -> str:
        parsed = urllib.parse.urlsplit(raw_request_path)
        req_path = parsed.path or "/"
        if "\x00" in req_path or ".." in Path(req_path).parts:
            raise LlmRouterConfigError(f"Unsafe proxy request path {req_path!r}", code="invalid_proxy_path")
        base = self.upstream_base_url.rstrip("/")
        if base.endswith("/v1") and (req_path == "/v1" or req_path.startswith("/v1/")):
            req_path = req_path[3:] or ""
        if req_path and not req_path.startswith("/"):
            req_path = "/" + req_path
        target = f"{base}{req_path}"
        if parsed.query:
            target = f"{target}?{parsed.query}"
        return target

    def _forward_request(
        self,
        *,
        method: str,
        raw_path: str,
        req_headers: Mapping[str, str],
        body_bytes: bytes,
    ) -> tuple[int, dict[str, str], bytes]:
        cand_tok = _extract_proxy_auth_token(req_headers)
        if not cand_tok or not hmac.compare_digest(cand_tok.encode("utf-8"), self.run_token.encode("utf-8")):
            with self._lock:
                self._rejected_count += 1
            err_body = json.dumps(
                {
                    "error": {
                        "message": "Unauthorized: invalid or missing CNS_RUN_TOKEN",
                        "type": "authentication_error",
                        "code": "invalid_run_token",
                    }
                }
            ).encode("utf-8")
            return 401, {"Content-Type": "application/json"}, err_body

        with self._lock:
            if self.budget_cap_usd is not None and self._spent_usd >= self.budget_cap_usd:
                self._rejected_count += 1
                err_body = json.dumps(
                    {
                        "error": {
                            "message": f"Loopback proxy budget_cap_usd ({self.budget_cap_usd:.4f}) exceeded",
                            "type": "budget_cap_exceeded",
                            "code": "budget_cap_exceeded",
                        }
                    }
                ).encode("utf-8")
                return 429, {"Content-Type": "application/json"}, err_body

        try:
            target_url = self._build_upstream_url(raw_path)
        except LlmRouterConfigError as exc:
            with self._lock:
                self._rejected_count += 1
            err_body = json.dumps({"error": {"message": str(exc), "type": "invalid_request_error"}}).encode("utf-8")
            return 400, {"Content-Type": "application/json"}, err_body

        eff_body = body_bytes
        req_model = ""
        if eff_body:
            try:
                parsed_json = json.loads(eff_body.decode("utf-8"))
                if isinstance(parsed_json, dict):
                    req_model = str(parsed_json.get("model") or "")
                    if self.max_tokens is not None:
                        mutated = False
                        for tok_key in ("max_tokens", "max_completion_tokens", "max_output_tokens"):
                            raw_mt = parsed_json.get(tok_key)
                            if isinstance(raw_mt, int) and not isinstance(raw_mt, bool) and raw_mt > self.max_tokens:
                                parsed_json[tok_key] = self.max_tokens
                                mutated = True
                        if mutated:
                            eff_body = json.dumps(parsed_json, ensure_ascii=False).encode("utf-8")
            except (json.JSONDecodeError, UnicodeDecodeError):
                pass

        out_headers: dict[str, str] = {}
        for hk, hv in req_headers.items():
            low = str(hk).lower()
            if low in _PROXY_STRIP_REQ_HEADERS:
                continue
            if low in _PROXY_SAFE_FWD_HEADERS:
                out_headers[hk] = str(hv)
        out_headers.setdefault("Accept", "application/json")
        out_headers.setdefault("User-Agent", f"SwarmCNS-LoopbackProxy/{CNS_VERSION}")

        is_anthropic = self.provider == "anthropic" or "/messages" in raw_path
        if is_anthropic:
            if self._upstream_api_key:
                out_headers["x-api-key"] = self._upstream_api_key
            out_headers.setdefault("anthropic-version", "2023-06-01")
        else:
            if self._upstream_api_key:
                out_headers["Authorization"] = f"Bearer {self._upstream_api_key}"

        req = urllib.request.Request(
            target_url,
            data=eff_body if method in ("POST", "PUT", "PATCH") else None,
            headers=out_headers,
            method=method,
        )
        opener = _build_llm_opener(is_loopback=self._upstream_is_loopback)
        try:
            with opener.open(req, timeout=self.timeout_seconds) as resp:
                resp_status = int(getattr(resp, "status", None) or resp.getcode() or 200)
                resp_bytes = _read_bounded_response(resp, max_bytes=MAX_RESPONSE_BYTES)
                resp_ct = str(resp.headers.get("Content-Type") or "application/json")
        except urllib.error.HTTPError as exc:
            resp_status = int(getattr(exc, "code", 502) or 502)
            try:
                resp_bytes = exc.read(MAX_RESPONSE_BYTES) if hasattr(exc, "read") else b""
            except Exception:
                resp_bytes = b""
            if not resp_bytes:
                resp_bytes = json.dumps({"error": {"message": _extract_http_error_detail(exc)}}).encode("utf-8")
            resp_ct = "application/json"
        except LlmRouterSSRFError as exc:
            err_body = json.dumps({"error": {"message": str(exc), "type": "ssrf_blocked"}}).encode("utf-8")
            return 502, {"Content-Type": "application/json"}, err_body
        except Exception as exc:  # noqa: BLE001
            err_body = json.dumps(
                {"error": {"message": _redact_http_error_text(f"Upstream proxy error: {exc}")}}
            ).encode("utf-8")
            return 502, {"Content-Type": "application/json"}, err_body

        tok_delta, cost_delta = _extract_proxy_response_usage(
            resp_bytes, model=req_model, provider=self.provider
        )
        with self._lock:
            self._request_count += 1
            self._total_tokens += tok_delta
            self._spent_usd = round(self._spent_usd + cost_delta, 8)

        return resp_status, {"Content-Type": resp_ct}, resp_bytes

    def start(self) -> "LoopbackLlmProxy":
        if self._server is not None:
            return self
        proxy = self

        class _ProxyHandler(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                return

            def _handle_method(self, method: str) -> None:
                raw_cl = self.headers.get("Content-Length")
                body = b""
                if raw_cl is not None:
                    try:
                        cl = int(raw_cl)
                    except ValueError:
                        self.send_error(400, "Invalid Content-Length")
                        return
                    if cl < 0 or cl > MAX_RESPONSE_BYTES:
                        self.send_error(413, "Request body too large")
                        return
                    if cl > 0:
                        body = self.rfile.read(cl)
                hdr_map = {str(k): str(v) for k, v in self.headers.items()}
                status, resp_hdrs, resp_body = proxy._forward_request(
                    method=method,
                    raw_path=self.path,
                    req_headers=hdr_map,
                    body_bytes=body,
                )
                self.send_response(status)
                for hk, hv in resp_hdrs.items():
                    self.send_header(hk, hv)
                self.send_header("Content-Length", str(len(resp_body)))
                self.send_header("Connection", "close")
                self.end_headers()
                if method != "HEAD" and resp_body:
                    self.wfile.write(resp_body)

            def do_POST(self) -> None:  # noqa: N802
                self._handle_method("POST")

            def do_GET(self) -> None:  # noqa: N802
                self._handle_method("GET")

        class _LoopbackServer(http.server.ThreadingHTTPServer):
            allow_reuse_address = True
            daemon_threads = True

        self._server = _LoopbackServer(("127.0.0.1", 0), _ProxyHandler)
        self._port = int(self._server.server_address[1])
        self._thread = threading.Thread(
            target=self._server.serve_forever,
            kwargs={"poll_interval": 0.1},
            name=f"cns-llm-proxy-{self._port}",
            daemon=True,
        )
        self._thread.start()
        return self

    def stop(self) -> None:
        srv = self._server
        thr = self._thread
        self._server = None
        self._thread = None
        if srv is not None:
            try:
                srv.shutdown()
            except Exception:
                pass
            try:
                srv.server_close()
            except Exception:
                pass
        if thr is not None and thr.is_alive():
            thr.join(timeout=5.0)
        self._port = 0

    def close(self) -> None:
        self.stop()

    def __enter__(self) -> "LoopbackLlmProxy":
        return self.start()

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.stop()


__all__ = [
    "ALL_TASK_SURFACES",
    "CIRCUIT_BREAKER_COOLDOWNS",
    "CIRCUIT_BREAKER_THRESHOLD",
    "COST_TIERS",
    "COST_TIER_RANK",
    "DEFAULT_MAX_TOKENS_PER_CALL",
    "DEFAULT_SETTINGS",
    "DEFAULT_TIMEOUT_SECONDS",
    "LOOPBACK_HOSTS",
    "MAX_FALLBACK_HOPS",
    "MAX_RESPONSE_BYTES",
    "MODEL_ROUTING_BUDGET_GATE_DECISIONS",
    "PROVIDER_CATALOG",
    "PROVIDER_MAP",
    "RESERVED_TASK_SURFACES",
    "SAFE_ENV_VAR_RE",
    "SAFE_PROFILE_NAME_RE",
    "TASK_SURFACES",
    "LlmResult",
    "LlmRouterConfigError",
    "LlmRouterError",
    "LlmRouterSSRFError",
    "LoopbackLlmProxy",
    "apply_preset_config",
    "evaluate_model_routing_budget_gate",
    "infer_cost_tier",
    "load_effective_models_config",
    "models_config_path",
    "models_lock",
    "reset_circuit_breakers",
    "resolve_model_family",
    "route_llm_call",
    "sanitize_profile",
    "save_models_config",
    "summarize_models_status",
    "test_model_connection",
    "validate_outbound_llm_url",
]
