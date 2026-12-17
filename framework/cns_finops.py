"""Pure-stdlib Empirical FinOps Ledger, Pricing Resolver, Attribution Gate & Leaderboard Engine.

Pure Python 3.10+ stdlib + sibling EOS modules (``_atomic``, ``cns_config``,
``cns_device``, ``cns_privacy``, ``cns_security``). Zero third-party runtime
dependencies beyond PyYAML (via ``cns_config`` / ``cns_privacy``), zero network
imports, zero ``shell=True``, and zero nested ``epic_lock`` + ``board_lock``.
"""

from __future__ import annotations

import collections
import hashlib
import inspect
import json
import math
import os
import re
import statistics
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Mapping, Sequence

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover - Python <3.9 fallback
    ZoneInfo = None  # type: ignore[assignment]

try:
    import fcntl
except ImportError:  # pragma: no cover - non-POSIX fallback
    fcntl = None  # type: ignore[assignment]

try:
    from _atomic import atomic_write_text
except ImportError:  # pragma: no cover - package-relative fallback
    from ._atomic import atomic_write_text

try:
    import cns_config
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_config

try:
    import cns_device
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_device

try:
    import cns_privacy
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_privacy

try:
    import cns_security
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_security


FINOPS_ATTRIBUTION_GATE_DECISIONS: tuple[str, ...] = (
    "redact_private_from_share",
    "bucket_unattributed",
    "attribute_rework",
    "attribute_verified_explicit",
    "attribute_verified_estimated",
)

VALID_COST_SOURCES: tuple[str, ...] = (
    "explicit",
    "user_pricing_table",
    "estimated_fallback",
    "prefix_fallback",
    "unattributed",
)

VALID_ATTEMPT_OUTCOMES: tuple[str, ...] = (
    "active",
    "verified_done",
    "rework_reclaim",
    "rework_verify_fail",
    "rework_rewind",
    "abandoned",
)

REWORK_ATTEMPT_OUTCOMES: frozenset[str] = frozenset({
    "rework_reclaim",
    "rework_verify_fail",
    "rework_rewind",
    "abandoned",
})

VALID_BILLING_MODES: tuple[str, ...] = ("api", "subscription", "local")
DEFAULT_MIN_SAMPLE_CARDS: int = 5
DEFAULT_PRICING_EFFECTIVE_DATE: str = "2026-12-08"
DEFAULT_PRICING_STALE_AFTER_DAYS: int = 90

# Explicit starter fallback rates (USD per 1M tokens) used only when neither
# <repo>/.eos-local/pricing.json nor ~/.eos/pricing.json defines a rate.
DEFAULT_PRICING_FALLBACK: dict[str, Any] = {
    "effective_date": DEFAULT_PRICING_EFFECTIVE_DATE,
    "stale_after_days": DEFAULT_PRICING_STALE_AFTER_DAYS,
    "devin_acu_usd": 2.25,
    "default_acu_usd": 2.25,
    "models": {
        "devin": {
            "acu_usd": 2.25,
            "billing_mode": "api",
        },
        "claude-sonnet-4-5": {
            "input_per_1m": 3.0,
            "output_per_1m": 15.0,
            "cache_read_per_1m": 0.30,
            "cache_write_per_1m": 3.75,
            "billing_mode": "api",
        },
        "claude-opus-4-5": {
            "input_per_1m": 15.0,
            "output_per_1m": 75.0,
            "cache_read_per_1m": 1.50,
            "cache_write_per_1m": 18.75,
            "billing_mode": "api",
        },
        "claude-haiku-4-5": {
            "input_per_1m": 0.80,
            "output_per_1m": 4.0,
            "cache_read_per_1m": 0.08,
            "cache_write_per_1m": 1.00,
            "billing_mode": "api",
        },
        # Starter estimates for newer multi-provider models (override via pricing.json).
        "claude-opus-5-5": {
            "input_per_1m": 5.0,
            "output_per_1m": 25.0,
            "cache_read_per_1m": 0.50,
            "cache_write_per_1m": 6.25,
            "billing_mode": "api",
        },
        "claude-sonnet-5-5": {
            "input_per_1m": 3.0,
            "output_per_1m": 15.0,
            "cache_read_per_1m": 0.30,
            "cache_write_per_1m": 3.75,
            "billing_mode": "api",
        },
        "claude-haiku-5-5": {
            "input_per_1m": 1.0,
            "output_per_1m": 5.0,
            "cache_read_per_1m": 0.10,
            "cache_write_per_1m": 1.25,
            "billing_mode": "api",
        },
        "claude-opus-4-6": {
            "input_per_1m": 5.0,
            "output_per_1m": 25.0,
            "cache_read_per_1m": 0.50,
            "cache_write_per_1m": 6.25,
            "billing_mode": "api",
        },
        "claude-sonnet-4-6": {
            "input_per_1m": 3.0,
            "output_per_1m": 15.0,
            "cache_read_per_1m": 0.30,
            "cache_write_per_1m": 3.75,
            "billing_mode": "api",
        },
        "claude-3-7-sonnet": {
            "input_per_1m": 3.0,
            "output_per_1m": 15.0,
            "cache_read_per_1m": 0.30,
            "cache_write_per_1m": 3.75,
            "billing_mode": "api",
        },
        "claude-3-5-sonnet": {
            "input_per_1m": 3.0,
            "output_per_1m": 15.0,
            "cache_read_per_1m": 0.30,
            "cache_write_per_1m": 3.75,
            "billing_mode": "api",
        },
        "claude-3-5-haiku": {
            "input_per_1m": 0.80,
            "output_per_1m": 4.0,
            "cache_read_per_1m": 0.08,
            "cache_write_per_1m": 1.00,
            "billing_mode": "api",
        },
        "gpt-6.3": {
            "input_per_1m": 2.50,
            "output_per_1m": 15.0,
            "cache_read_per_1m": 0.25,
            "billing_mode": "api",
        },
        "gpt-6.3-astra": {
            "input_per_1m": 2.50,
            "output_per_1m": 15.0,
            "cache_read_per_1m": 0.25,
            "billing_mode": "api",
        },
        "gpt-6": {
            "input_per_1m": 2.50,
            "output_per_1m": 15.0,
            "cache_read_per_1m": 0.25,
            "billing_mode": "api",
        },
        "codex-auto": {
            "input_per_1m": 1.50,
            "output_per_1m": 10.0,
            "cache_read_per_1m": 0.15,
            "billing_mode": "api",
        },
        "codex-auto-review": {
            "input_per_1m": 1.50,
            "output_per_1m": 10.0,
            "cache_read_per_1m": 0.15,
            "billing_mode": "api",
        },
        "gpt-5.4": {
            "input_per_1m": 2.50,
            "output_per_1m": 15.0,
            "cache_read_per_1m": 0.25,
            "billing_mode": "api",
        },
        "gpt-5.4-mini": {
            "input_per_1m": 0.40,
            "output_per_1m": 1.60,
            "cache_read_per_1m": 0.04,
            "billing_mode": "api",
        },
        "gpt-5.4-nano": {
            "input_per_1m": 0.10,
            "output_per_1m": 0.40,
            "cache_read_per_1m": 0.01,
            "billing_mode": "api",
        },
        "gpt-5.3": {
            "input_per_1m": 1.75,
            "output_per_1m": 14.0,
            "cache_read_per_1m": 0.175,
            "billing_mode": "api",
        },
        "gpt-5.3-codex": {
            "input_per_1m": 1.75,
            "output_per_1m": 14.0,
            "cache_read_per_1m": 0.175,
            "billing_mode": "api",
        },
        "gpt-5.3-codex-spark": {
            "input_per_1m": 0.50,
            "output_per_1m": 2.00,
            "cache_read_per_1m": 0.05,
            "billing_mode": "api",
        },
        "gpt-5.2": {
            "input_per_1m": 1.75,
            "output_per_1m": 14.0,
            "cache_read_per_1m": 0.175,
            "billing_mode": "api",
        },
        "gpt-5.2-codex": {
            "input_per_1m": 1.75,
            "output_per_1m": 14.0,
            "cache_read_per_1m": 0.175,
            "billing_mode": "api",
        },
        "gpt-5-mini": {
            "input_per_1m": 0.25,
            "output_per_1m": 2.0,
            "cache_read_per_1m": 0.025,
            "billing_mode": "api",
        },
        "gpt-4o": {
            "input_per_1m": 2.50,
            "output_per_1m": 10.0,
            "cache_read_per_1m": 1.25,
            "billing_mode": "api",
        },
        "gpt-4o-mini": {
            "input_per_1m": 0.15,
            "output_per_1m": 0.60,
            "cache_read_per_1m": 0.075,
            "billing_mode": "api",
        },
        "o4-mini": {
            "input_per_1m": 1.10,
            "output_per_1m": 4.40,
            "cache_read_per_1m": 0.275,
            "billing_mode": "api",
        },
        "o3-mini": {
            "input_per_1m": 1.10,
            "output_per_1m": 4.40,
            "cache_read_per_1m": 0.55,
            "billing_mode": "api",
        },
        "gemini-3.1-pro": {
            "input_per_1m": 2.0,
            "output_per_1m": 12.0,
            "cache_read_per_1m": 0.20,
            "billing_mode": "api",
        },
        "gemini-3-pro": {
            "input_per_1m": 2.0,
            "output_per_1m": 12.0,
            "cache_read_per_1m": 0.20,
            "billing_mode": "api",
        },
        "gemini-3-flash": {
            "input_per_1m": 0.50,
            "output_per_1m": 3.0,
            "cache_read_per_1m": 0.05,
            "billing_mode": "api",
        },
        "gemini-4-neon": {
            "input_per_1m": 2.0,
            "output_per_1m": 12.0,
            "cache_read_per_1m": 0.20,
            "billing_mode": "api",
        },
        "gemini-4-neon-tiered": {
            "input_per_1m": 2.0,
            "output_per_1m": 12.0,
            "cache_read_per_1m": 0.20,
            "billing_mode": "api",
        },
        "gemini-4-neon-tiered-low": {
            "input_per_1m": 2.0,
            "output_per_1m": 12.0,
            "cache_read_per_1m": 0.20,
            "billing_mode": "api",
        },
        "gemini-4-neon-tiered-medium": {
            "input_per_1m": 2.0,
            "output_per_1m": 12.0,
            "cache_read_per_1m": 0.20,
            "billing_mode": "api",
        },
        "gemini-4-neon-tiered-high": {
            "input_per_1m": 2.0,
            "output_per_1m": 12.0,
            "cache_read_per_1m": 0.20,
            "billing_mode": "api",
        },
        "gemini-4-neon-tiered-xhigh": {
            "input_per_1m": 2.0,
            "output_per_1m": 12.0,
            "cache_read_per_1m": 0.20,
            "billing_mode": "api",
        },
        "gemini-4-hydrogen": {
            "input_per_1m": 0.50,
            "output_per_1m": 3.0,
            "cache_read_per_1m": 0.05,
            "billing_mode": "api",
        },
        "gemini-4-hydrogen-tiered": {
            "input_per_1m": 0.50,
            "output_per_1m": 3.0,
            "cache_read_per_1m": 0.05,
            "billing_mode": "api",
        },
        "gemini-4-hydrogen-tiered-low": {
            "input_per_1m": 0.50,
            "output_per_1m": 3.0,
            "cache_read_per_1m": 0.05,
            "billing_mode": "api",
        },
        "gemini-4-hydrogen-tiered-medium": {
            "input_per_1m": 0.50,
            "output_per_1m": 3.0,
            "cache_read_per_1m": 0.05,
            "billing_mode": "api",
        },
        "gemini-4-hydrogen-tiered-high": {
            "input_per_1m": 0.50,
            "output_per_1m": 3.0,
            "cache_read_per_1m": 0.05,
            "billing_mode": "api",
        },
        "gemini-4-hydrogen-tiered-xhigh": {
            "input_per_1m": 0.50,
            "output_per_1m": 3.0,
            "cache_read_per_1m": 0.05,
            "billing_mode": "api",
        },
        "gemini-4-carbon": {
            "input_per_1m": 1.25,
            "output_per_1m": 10.0,
            "cache_read_per_1m": 0.125,
            "billing_mode": "api",
        },
        "gemini-4-carbon-tiered": {
            "input_per_1m": 1.25,
            "output_per_1m": 10.0,
            "cache_read_per_1m": 0.125,
            "billing_mode": "api",
        },
        "gemini-4-carbon-tiered-low": {
            "input_per_1m": 1.25,
            "output_per_1m": 10.0,
            "cache_read_per_1m": 0.125,
            "billing_mode": "api",
        },
        "gemini-4-carbon-tiered-medium": {
            "input_per_1m": 1.25,
            "output_per_1m": 10.0,
            "cache_read_per_1m": 0.125,
            "billing_mode": "api",
        },
        "gemini-4-carbon-tiered-high": {
            "input_per_1m": 1.25,
            "output_per_1m": 10.0,
            "cache_read_per_1m": 0.125,
            "billing_mode": "api",
        },
        "gemini-4-carbon-tiered-xhigh": {
            "input_per_1m": 1.25,
            "output_per_1m": 10.0,
            "cache_read_per_1m": 0.125,
            "billing_mode": "api",
        },
        "gemini-4-helium": {
            "input_per_1m": 0.25,
            "output_per_1m": 1.50,
            "cache_read_per_1m": 0.025,
            "billing_mode": "api",
        },
        "gemini-4-helium-tiered": {
            "input_per_1m": 0.25,
            "output_per_1m": 1.50,
            "cache_read_per_1m": 0.025,
            "billing_mode": "api",
        },
        "gemini-4-helium-tiered-low": {
            "input_per_1m": 0.25,
            "output_per_1m": 1.50,
            "cache_read_per_1m": 0.025,
            "billing_mode": "api",
        },
        "gemini-4-helium-tiered-medium": {
            "input_per_1m": 0.25,
            "output_per_1m": 1.50,
            "cache_read_per_1m": 0.025,
            "billing_mode": "api",
        },
        "gemini-4-helium-tiered-high": {
            "input_per_1m": 0.25,
            "output_per_1m": 1.50,
            "cache_read_per_1m": 0.025,
            "billing_mode": "api",
        },
        "gemini-4-helium-tiered-xhigh": {
            "input_per_1m": 0.25,
            "output_per_1m": 1.50,
            "cache_read_per_1m": 0.025,
            "billing_mode": "api",
        },
        "deepseek-v3.2": {
            "input_per_1m": 0.28,
            "output_per_1m": 0.42,
            "cache_read_per_1m": 0.028,
            "billing_mode": "api",
        },
        "deepseek-r1": {
            "input_per_1m": 0.55,
            "output_per_1m": 2.19,
            "cache_read_per_1m": 0.14,
            "billing_mode": "api",
        },
        "grok-4": {
            "input_per_1m": 3.0,
            "output_per_1m": 15.0,
            "cache_read_per_1m": 0.75,
            "billing_mode": "api",
        },
        "grok-code-fast-1": {
            "input_per_1m": 0.20,
            "output_per_1m": 1.50,
            "cache_read_per_1m": 0.02,
            "billing_mode": "api",
        },
        "llama-4-maverick": {
            "input_per_1m": 0.27,
            "output_per_1m": 0.85,
            "cache_read_per_1m": 0.0,
            "billing_mode": "api",
        },
        "llama-4-scout": {
            "input_per_1m": 0.18,
            "output_per_1m": 0.59,
            "cache_read_per_1m": 0.0,
            "billing_mode": "api",
        },
        "codestral-latest": {
            "input_per_1m": 0.30,
            "output_per_1m": 0.90,
            "cache_read_per_1m": 0.0,
            "billing_mode": "api",
        },
        "mistral-medium-latest": {
            "input_per_1m": 0.40,
            "output_per_1m": 2.0,
            "cache_read_per_1m": 0.0,
            "billing_mode": "api",
        },
        "gpt-5": {
            "input_per_1m": 1.25,
            "output_per_1m": 10.0,
            "cache_read_per_1m": 0.125,
            "billing_mode": "api",
        },
        "gpt-5-codex": {
            "input_per_1m": 1.25,
            "output_per_1m": 10.0,
            "cache_read_per_1m": 0.125,
            "billing_mode": "api",
        },
        "o3": {
            "input_per_1m": 2.0,
            "output_per_1m": 8.0,
            "cache_read_per_1m": 0.50,
            "billing_mode": "api",
        },
        "gemini-2.5-pro": {
            "input_per_1m": 1.25,
            "output_per_1m": 10.0,
            "cache_read_per_1m": 0.31,
            "billing_mode": "api",
        },
        "gemini-2.5-flash": {
            "input_per_1m": 0.30,
            "output_per_1m": 2.50,
            "cache_read_per_1m": 0.075,
            "billing_mode": "api",
        },
        "gpt-4.1": {
            "input_per_1m": 2.0,
            "output_per_1m": 8.0,
            "cache_read_per_1m": 0.50,
            "billing_mode": "api",
        },
        "gpt-4.1-mini": {
            "input_per_1m": 0.40,
            "output_per_1m": 1.60,
            "cache_read_per_1m": 0.10,
            "billing_mode": "api",
        },
        "deepseek-chat": {
            "input_per_1m": 0.27,
            "output_per_1m": 1.10,
            "cache_read_per_1m": 0.07,
            "billing_mode": "api",
        },
        "deepseek-reasoner": {
            "input_per_1m": 0.55,
            "output_per_1m": 2.19,
            "cache_read_per_1m": 0.14,
            "billing_mode": "api",
        },
        "grok-3": {
            "input_per_1m": 3.0,
            "output_per_1m": 15.0,
            "cache_read_per_1m": 0.75,
            "billing_mode": "api",
        },
        "grok-3-mini": {
            "input_per_1m": 0.30,
            "output_per_1m": 0.50,
            "cache_read_per_1m": 0.075,
            "billing_mode": "api",
        },
        "llama-3.3-70b-versatile": {
            "input_per_1m": 0.59,
            "output_per_1m": 0.79,
            "cache_read_per_1m": 0.0,
            "billing_mode": "api",
        },
        "mistral-small-latest": {
            "input_per_1m": 0.10,
            "output_per_1m": 0.30,
            "cache_read_per_1m": 0.0,
            "billing_mode": "api",
        },
        "mistral-large-latest": {
            "input_per_1m": 2.0,
            "output_per_1m": 6.0,
            "cache_read_per_1m": 0.0,
            "billing_mode": "api",
        },
        "ollama": {
            "input_per_1m": 0.0,
            "output_per_1m": 0.0,
            "cache_read_per_1m": 0.0,
            "billing_mode": "local",
        },
    },
}

_CARD_ID_STAGE_RE = re.compile(r"^([A-Za-z0-9]+)-")
# Legacy lifecycle markers stamped ``stage=release|reclaim`` instead of the card's real stage.
# These are never card stages, so a known card's own stage (or the card-id prefix) wins.
LIFECYCLE_MARKER_STAGES: frozenset[str] = frozenset({"RELEASE", "RECLAIM", "VERIFY"})
_HISTORY_LINE_RE = re.compile(
    r"^\s*[-*]\s+(\d{4}-\d{2}-\d{2}(?:[T\s]\d{1,2}:\d{2}(?::\d{2})?(?:\s*(?:ET|EST|EDT|UTC|Z))?)?)\s*(?:—|--|-|:)\s*(.+?)\s*$"
)
_HISTORY_HEADING_RE = re.compile(r"^##\s+History\s*$", re.IGNORECASE)
_ANY_H2_RE = re.compile(r"^#{1,2}\s+")
_UNIX_USER_PATH_RE = re.compile(r"(?:/Users/[^/\s\"'`]+(?:/[^\s\"'`|]*)?|/home/[^/\s\"'`]+(?:/[^\s\"'`|]*)?)")
_WIN_USER_PATH_RE = re.compile(r"[A-Za-z]:\\Users\\[^\\\s\"'`]+(?:\\[^\s\"'`|]*)?")
_EOS_LOCAL_PATH_RE = re.compile(r"(?:[^\s\"'`|]*/)?\.eos-local(?:/[^\s\"'`|]*)?")
_SHARE_SECRET_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bsk-[A-Za-z0-9]{20,}\b"),
    re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"),
    re.compile(r"-----BEGIN (?:RSA |OPENSSH |EC |DSA )?PRIVATE KEY-----"),
)


def evaluate_finops_attribution_gate(
    has_card_uid: bool,
    card_verified_done: bool,
    is_rework_attempt: bool,
    cost_source_known: bool,
    is_private_card: bool,
    is_public_share: bool,
) -> str:
    """Pure 64-state finite attribution & anti-leak decision gate for FinOps reporting."""
    if is_private_card and is_public_share:
        return "redact_private_from_share"
    if not has_card_uid:
        return "bucket_unattributed"
    if is_rework_attempt:
        return "attribute_rework"
    if not card_verified_done:
        return "bucket_unattributed"
    if cost_source_known:
        return "attribute_verified_explicit"
    return "attribute_verified_estimated"


def finops_rollup_path(repo_root: Path | str) -> Path:
    """Return the gitignored durable FinOps rollup path (``.cns-local/finops_rollup.json`` or ``.eos-local/...``)."""
    root = Path(repo_root).expanduser().resolve()
    local_dir = root / ".cns-local"
    if not (local_dir.exists() or local_dir.is_symlink()) and ((root / ".eos-local").exists() or (root / ".eos-local").is_symlink()):
        local_dir = root / ".eos-local"
    return local_dir / "finops_rollup.json"


def local_pricing_path(repo_root: Path | str) -> Path:
    """Return the per-repo pricing override path (``.cns-local/pricing.json`` or ``.eos-local/...``)."""
    root = Path(repo_root).expanduser().resolve()
    local_dir = root / ".cns-local"
    if not (local_dir.exists() or local_dir.is_symlink()) and ((root / ".eos-local").exists() or (root / ".eos-local").is_symlink()):
        local_dir = root / ".eos-local"
    return local_dir / "pricing.json"


def global_pricing_path() -> Path:
    """Return the user-global pricing override path (``~/.cns/pricing.json`` or ``~/.eos/pricing.json``)."""
    env_home = (
        os.environ.get("CNS_GLOBAL_HOME", "").strip()
        or os.environ.get("EOS_GLOBAL_HOME", "").strip()
    )
    if env_home:
        return Path(env_home).expanduser() / "pricing.json"
    cand_new = Path.home() / ".cns" / "pricing.json"
    if cand_new.exists():
        return cand_new
    cand_old = Path.home() / ".eos" / "pricing.json"
    if cand_old.exists():
        return cand_old
    return cand_new


def _write_json_0600(path: Path, payload_obj: dict[str, Any]) -> Path:
    text = json.dumps(payload_obj, indent=2, sort_keys=True) + "\n"
    write_kwargs: dict[str, Any] = {}
    if "mode" in inspect.signature(atomic_write_text).parameters:
        write_kwargs["mode"] = 0o600
    atomic_write_text(path, text, **write_kwargs)
    if "mode" not in write_kwargs:
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
    return path


@contextmanager
def _finops_rollup_lock(repo_root: Path | str) -> Iterator[None]:
    """Serialize read-modify-write updates on ``.eos-local/finops_rollup.json``."""
    lock_path = finops_rollup_path(repo_root).parent / "finops_rollup.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    if fcntl is None:
        yield
        return
    with lock_path.open("a+b") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


def _utc_iso(epoch: float | None = None) -> str:
    ref = float(epoch) if epoch is not None else time.time()
    return (
        datetime.fromtimestamp(ref, tz=timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def _nonneg_int(val: Any) -> int:
    if isinstance(val, bool) or val is None:
        return 0
    try:
        num = int(val)
    except (TypeError, ValueError):
        return 0
    return num if num > 0 else 0


def _nonneg_float(val: Any) -> float:
    if isinstance(val, bool) or val is None:
        return 0.0
    try:
        num = float(val)
    except (TypeError, ValueError):
        return 0.0
    return num if (math.isfinite(num) and num > 0.0) else 0.0


def _parse_iso_epoch(raw: Any) -> float | None:
    if not isinstance(raw, str):
        return None
    s = raw.strip()
    if not s:
        return None
    # Support "YYYY-MM-DD HH:MM ET" / "EST" / "EDT" / "UTC" or plain ISO-8601
    m_et = re.match(
        r"^(\d{4}-\d{2}-\d{2})[T\s](\d{1,2}):(\d{2})(?::(\d{2}))?(?:\s*(ET|EST|EDT|UTC))?$",
        s,
        re.IGNORECASE,
    )
    if m_et:
        day_s, hh, mm, ss, tz_tok = (
            m_et.group(1),
            int(m_et.group(2)),
            int(m_et.group(3)),
            int(m_et.group(4) or 0),
            (m_et.group(5) or "").upper(),
        )
        try:
            naive = datetime.strptime(f"{day_s} {hh:02d}:{mm:02d}:{ss:02d}", "%Y-%m-%d %H:%M:%S")
            if tz_tok == "ET":
                if ZoneInfo is not None:
                    try:
                        return naive.replace(tzinfo=ZoneInfo("America/New_York")).timestamp()
                    except Exception:  # noqa: BLE001
                        pass
                from datetime import timedelta
                return naive.replace(tzinfo=timezone(timedelta(hours=-5))).timestamp()
            if tz_tok == "EST":
                from datetime import timedelta
                return naive.replace(tzinfo=timezone(timedelta(hours=-5))).timestamp()
            if tz_tok == "EDT":
                from datetime import timedelta
                return naive.replace(tzinfo=timezone(timedelta(hours=-4))).timestamp()
            return naive.replace(tzinfo=timezone.utc).timestamp()
        except ValueError:
            return None
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        try:
            return datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()
        except ValueError:
            return None
    cand = s[:-1] + "+00:00" if s.endswith("Z") else s
    try:
        dt = datetime.fromisoformat(cand)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.timestamp()
    except ValueError:
        return None


_ANTIGRAVITY_UUID_RE = re.compile(
    r"([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})"
)


def discover_active_session_id(env: Mapping[str, str] | None = None) -> str:
    """Discover the active IDE / CLI conversation/session ID from ambient env vars (zero network)."""
    src = os.environ if env is None else env
    for key in (
        "ANTIGRAVITY_CONVERSATION_ID",
        "CNS_SESSION_ID",
        "EOS_SESSION_ID",
        "CLAUDE_SESSION_ID",
        "CLAUDE_CODE_SESSION_ID",
        "CODEX_THREAD_ID",
        "CODEX_SESSION_ID",
        "CURSOR_SESSION_ID",
        "CURSOR_TRACE_ID",
    ):
        val = str(src.get(key) or "").strip()
        if val:
            return val
    for dir_key in ("ANTIGRAVITY_ARTIFACT_DIR", "ANTIGRAVITY_BRAIN_DIR"):
        raw_dir = str(src.get(dir_key) or "").strip()
        if not raw_dir:
            continue
        m_uuid = _ANTIGRAVITY_UUID_RE.search(raw_dir)
        if m_uuid:
            return m_uuid.group(1)
        parts = Path(raw_dir).parts
        for idx, part in enumerate(parts[:-1]):
            if part == "brain":
                cand = parts[idx + 1]
                if cand and cand not in (".", "..", ".system_generated"):
                    return cand
    return ""


def compute_cache_hit_metrics(
    tool: str,
    input_tokens: int,
    cache_read_tokens: int,
    cache_write_tokens: int = 0,
) -> dict[str, Any]:
    """Compute vendor-accurate prompt cache hit metrics without double-counting.

    - Antigravity (``antigravity``): ``denom = input_tokens + cache_read_tokens``
    - Claude Code (``claude`` / ``claude_code`` / ``claude-code``):
      ``denom = input_tokens + cache_write_tokens + cache_read_tokens``
    - Codex (``codex``): ``parse_codex_jsonl()`` stores ``input_tokens`` inclusive of
      ``cached_input_tokens``, so ``denom = max(input_tokens, cache_read_tokens)``
    - Other / generic tools: ``denom = input_tokens + cache_write_tokens + cache_read_tokens``
    """
    clean_tool = str(tool or "").strip().lower()
    in_tok = _nonneg_int(input_tokens)
    cr_tok = _nonneg_int(cache_read_tokens)
    cw_tok = _nonneg_int(cache_write_tokens)

    if clean_tool == "antigravity":
        denom = in_tok + cr_tok
    elif clean_tool in ("claude", "claude_code", "claude-code"):
        denom = in_tok + cw_tok + cr_tok
    elif clean_tool == "codex":
        denom = max(in_tok, cr_tok)
    else:
        denom = in_tok + cw_tok + cr_tok

    if denom <= 0:
        return {
            "cache_read_tokens": cr_tok,
            "cache_write_tokens": cw_tok,
            "cache_denom_tokens": 0,
            "cache_hit_ratio": None,
            "cache_hit_pct": None,
        }

    ratio = max(0.0, min(1.0, min(cr_tok, denom) / float(denom)))
    return {
        "cache_read_tokens": cr_tok,
        "cache_write_tokens": cw_tok,
        "cache_denom_tokens": denom,
        "cache_hit_ratio": round(ratio, 4),
        "cache_hit_pct": round(ratio * 100.0, 1),
    }


def resolve_model_family(raw_model_or_tool: Any, *, provider: str = "") -> str:
    """Resolve raw model, OpenRouter slug, or tool name to canonical family."""
    try:
        import cns_llm_router
    except ImportError:  # pragma: no cover - package-relative fallback
        from . import cns_llm_router
    return cns_llm_router.resolve_model_family(raw_model_or_tool, provider=provider, include_devin=True)


def _normalize_model_family(raw_model_or_tool: Any) -> str:
    fam = resolve_model_family(raw_model_or_tool)
    if fam == "unknown":
        low = str(raw_model_or_tool or "").strip().lower()
        if "gemini" in low or (
            "antigravity" in low and any(tok in low for tok in ("neon", "hydrogen", "carbon", "helium"))
        ):
            return "google_gemini"
    return fam


def _normalize_pricing_model_entry(raw: Any, *, origin: str) -> dict[str, Any]:
    if not isinstance(raw, dict):
        return {
            "input_per_1m": 0.0,
            "output_per_1m": 0.0,
            "cache_read_per_1m": 0.0,
            "billing_mode": "api",
            "_origin": origin,
        }
    mode = str(raw.get("billing_mode") or "api").strip().lower() or "api"
    if mode not in VALID_BILLING_MODES:
        raise ValueError(
            f"Invalid pricing billing_mode {mode!r} (expected one of {', '.join(VALID_BILLING_MODES)})"
        )
    in_rate = _nonneg_float(
        raw.get("input_per_1m") if "input_per_1m" in raw else raw.get("price_per_1m_input")
    )
    out_rate = _nonneg_float(
        raw.get("output_per_1m") if "output_per_1m" in raw else raw.get("price_per_1m_output")
    )
    cache_rate = _nonneg_float(
        raw.get("cache_read_per_1m") if "cache_read_per_1m" in raw else raw.get("price_per_1m_cache_read")
    )
    has_cache_write = "cache_write_per_1m" in raw or "price_per_1m_cache_write" in raw
    cache_write_rate: float | None = None
    if has_cache_write:
        raw_cw = raw.get("cache_write_per_1m") if "cache_write_per_1m" in raw else raw.get("price_per_1m_cache_write")
        if raw_cw is not None:
            cache_write_rate = 0.0 if mode in ("subscription", "local") else _nonneg_float(raw_cw)
    if mode in ("subscription", "local"):
        in_rate = 0.0
        out_rate = 0.0
        cache_rate = 0.0
    out_entry: dict[str, Any] = {
        "input_per_1m": in_rate,
        "output_per_1m": out_rate,
        "cache_read_per_1m": cache_rate,
        "billing_mode": mode,
        "_origin": origin,
    }
    if cache_write_rate is not None:
        out_entry["cache_write_per_1m"] = cache_write_rate
    if "acu_usd" in raw and raw.get("acu_usd") is not None:
        out_entry["acu_usd"] = 0.0 if mode in ("subscription", "local") else _nonneg_float(raw.get("acu_usd"))
    return out_entry


def _read_pricing_file(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    raw = path.read_text(encoding="utf-8")
    if not raw.strip():
        return {}
    try:
        loaded = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in pricing file {path}: {exc}") from exc
    if not isinstance(loaded, dict):
        raise ValueError(f"Pricing file {path} must contain a JSON object, got {type(loaded).__name__}")
    return loaded


def load_pricing_table(repo_root: Path | str | None = None) -> dict[str, Any]:
    """Load effective pricing table with precedence: repo local -> user global -> DEFAULT_PRICING_FALLBACK."""
    global_path = global_pricing_path()
    global_raw = _read_pricing_file(global_path)
    local_path = local_pricing_path(repo_root) if repo_root is not None else None
    local_raw = _read_pricing_file(local_path) if local_path is not None else None

    if local_raw is not None:
        source = "repo_local"
        cost_source = "user_pricing_table"
        active_path = str(local_path)
    elif global_raw is not None:
        source = "user_global"
        cost_source = "user_pricing_table"
        active_path = str(global_path)
    else:
        source = "default_fallback"
        cost_source = "estimated_fallback"
        active_path = ""

    merged_models: dict[str, dict[str, Any]] = {}
    for m_name, m_cfg in (DEFAULT_PRICING_FALLBACK.get("models") or {}).items():
        merged_models[str(m_name).strip().lower()] = _normalize_pricing_model_entry(
            m_cfg, origin="default_fallback"
        )

    effective_date = str(DEFAULT_PRICING_FALLBACK.get("effective_date") or DEFAULT_PRICING_EFFECTIVE_DATE)
    stale_after_days = _nonneg_int(DEFAULT_PRICING_FALLBACK.get("stale_after_days")) or DEFAULT_PRICING_STALE_AFTER_DAYS
    devin_acu_usd = _nonneg_float(
        DEFAULT_PRICING_FALLBACK.get("devin_acu_usd")
        if "devin_acu_usd" in DEFAULT_PRICING_FALLBACK
        else DEFAULT_PRICING_FALLBACK.get("default_acu_usd")
    )
    default_acu_usd = _nonneg_float(
        DEFAULT_PRICING_FALLBACK.get("default_acu_usd")
        if "default_acu_usd" in DEFAULT_PRICING_FALLBACK
        else devin_acu_usd
    )
    devin_acu_origin = "default_fallback"

    for layer_origin, layer in (("user_global", global_raw), ("repo_local", local_raw)):
        if layer is None:
            continue
        if isinstance(layer.get("effective_date"), str) and layer["effective_date"].strip():
            effective_date = layer["effective_date"].strip()
        elif layer_origin == source:
            # User override without explicit effective_date is treated as fresh
            effective_date = ""
        if "stale_after_days" in layer and layer["stale_after_days"] is not None:
            parsed_days = _nonneg_int(layer.get("stale_after_days"))
            if parsed_days > 0:
                stale_after_days = parsed_days
        models_block = layer.get("models")
        layer_set_devin_model = False
        if isinstance(models_block, dict):
            for raw_name, raw_cfg in models_block.items():
                key = str(raw_name or "").strip().lower()
                if key:
                    norm_entry = _normalize_pricing_model_entry(raw_cfg, origin=layer_origin)
                    merged_models[key] = norm_entry
                    if key in ("devin", "devin-acu") and "acu_usd" in norm_entry:
                        devin_acu_usd = _nonneg_float(norm_entry.get("acu_usd"))
                        devin_acu_origin = layer_origin
                        layer_set_devin_model = True
        for acu_key in ("default_acu_usd", "acu_usd", "devin_acu_usd"):
            if acu_key in layer and layer[acu_key] is not None:
                parsed_acu = _nonneg_float(layer.get(acu_key))
                devin_acu_usd = parsed_acu
                if acu_key == "default_acu_usd":
                    default_acu_usd = parsed_acu
                devin_acu_origin = layer_origin
                if not layer_set_devin_model:
                    merged_models["devin"] = {
                        "input_per_1m": 0.0,
                        "output_per_1m": 0.0,
                        "cache_read_per_1m": 0.0,
                        "billing_mode": "api",
                        "acu_usd": parsed_acu,
                        "_origin": layer_origin,
                    }

    return {
        "source": source,
        "cost_source": cost_source,
        "pricing_path": active_path,
        "effective_date": effective_date,
        "stale_after_days": stale_after_days,
        "devin_acu_usd": devin_acu_usd,
        "default_acu_usd": default_acu_usd,
        "devin_acu_origin": devin_acu_origin,
        "models": merged_models,
    }


def check_pricing_staleness(
    pricing_table: dict[str, Any] | None = None,
    *,
    repo_root: Path | str | None = None,
    now_epoch: float | None = None,
) -> dict[str, Any]:
    """Evaluate whether active pricing uses fallback rates or exceeds ``stale_after_days``."""
    table = pricing_table if pricing_table is not None else load_pricing_table(repo_root)
    source = str(table.get("source") or "default_fallback")
    uses_fallback = source == "default_fallback"
    effective_date = str(table.get("effective_date") or "").strip()
    stale_after_days = _nonneg_int(table.get("stale_after_days")) or DEFAULT_PRICING_STALE_AFTER_DAYS
    ref_epoch = float(now_epoch) if now_epoch is not None else time.time()

    age_days: float | None = None
    is_stale = False
    if effective_date:
        eff_epoch = _parse_iso_epoch(effective_date)
        if eff_epoch is not None:
            age_days = max(0.0, (ref_epoch - eff_epoch) / 86400.0)
            if age_days > float(stale_after_days):
                is_stale = True

    warnings: list[str] = []
    if uses_fallback:
        warnings.append(
            "Using DEFAULT_PRICING_FALLBACK starter rates (cost_source='estimated_fallback'); "
            "configure repo or user pricing.json for exact billing."
        )
    if is_stale and age_days is not None:
        warnings.append(
            f"Pricing table effective_date {effective_date} is {int(age_days)} days old "
            f"(exceeds {stale_after_days}-day staleness threshold)."
        )

    return {
        "source": source,
        "cost_source": "estimated_fallback" if (uses_fallback or is_stale) else str(table.get("cost_source") or "user_pricing_table"),
        "uses_fallback": uses_fallback,
        "is_stale": is_stale,
        "age_days": round(age_days, 1) if age_days is not None else None,
        "stale_after_days": stale_after_days,
        "effective_date": effective_date,
        "warnings": warnings,
    }


_EFFORT_SUFFIX_RE = re.compile(
    r"(?:\s*\((?:xhigh|x-high|high|medium|med|low|minimal|max|none)\)|"
    r"[-_](?:xhigh|x-high|high|medium|med|low|minimal|max|none))$"
)
_CLAUDE_GEMINI_THINKING_SUFFIX_RE = re.compile(r"[-_]thinking$")
_SNAPSHOT_SUFFIX_RE = re.compile(
    r"^(?:-(?:\d{8}|\d{4}-\d{2}-\d{2}|\d{4}-\d{2}|\d{4}|latest)(?:-(?:latest|preview|exp|beta))?|[@:][A-Za-z0-9._-]+)$"
)
_VARIANT_TIER_TOKENS: frozenset[str] = frozenset({
    "mini",
    "nano",
    "pro",
    "flash",
    "lite",
    "haiku",
    "sonnet",
    "opus",
    "codex",
    "turbo",
    "thinking",
})


def _strip_effort_suffixes(name: str) -> str:
    """Strip trailing reasoning-effort tags (``-high``, ``-xhigh``, ``-medium``, ``-low``, ``(high)``; plus ``-thinking`` on Claude/Gemini) from a model slug."""
    out = str(name or "").strip().lower()
    is_claude_or_gemini = out.startswith(("claude", "gemini"))
    for _ in range(4):
        nxt = _EFFORT_SUFFIX_RE.sub("", out)
        if nxt == out and is_claude_or_gemini:
            nxt = _CLAUDE_GEMINI_THINKING_SUFFIX_RE.sub("", out)
        if nxt == out:
            break
        out = nxt
    return out


def _pricing_name_candidates(raw_model: str) -> list[str]:
    """Ordered, de-duplicated lookup names: raw, provider-stripped, effort-stripped, dot-normalized."""
    clean = str(raw_model or "").strip().lower()
    if not clean:
        return []
    base_names = [clean]
    if "/" in clean:
        base_names.append(clean.split("/", 1)[-1])
    bare_slug = clean.rsplit("/", 1)[-1]
    base_names.append(bare_slug)
    out: list[str] = []
    for nm in base_names:
        stripped = _strip_effort_suffixes(nm)
        for cand in (nm, stripped):
            variants = [cand]
            if cand.startswith("claude"):
                variants.append(re.sub(r"(\d)\.(\d)", r"\1-\2", cand))
            for v in variants:
                if v and v not in out:
                    out.append(v)
    return out


def _is_allowed_snapshot_prefix_match(cand_name: str, key: str) -> bool:
    """True only when ``cand_name`` extends ``key`` with a dated snapshot, ``-latest``, ``@tag``, or ``:tag``.

    Rejects version bumps (``gpt-5`` vs ``gpt-5.3``) and distinct model tiers/variants
    (``gpt-6`` vs ``gpt-6-mini`` or ``gpt-6-codex``).
    """
    if not key or not cand_name.startswith(key) or len(cand_name) <= len(key):
        return False
    suffix = cand_name[len(key):]
    if suffix[0] == ".":
        return False
    suffix_tokens = {tok for tok in re.split(r"[-._:@/]+", suffix.lower()) if tok}
    if suffix_tokens & _VARIANT_TIER_TOKENS:
        return False
    return bool(_SNAPSHOT_SUFFIX_RE.match(suffix))


def _match_pricing_model_detail(
    models: dict[str, dict[str, Any]],
    *,
    model: str = "",
    tool: str = "",
) -> tuple[str, dict[str, Any] | None, str]:
    """Return ``(matched_key, entry, match_type)`` where ``match_type`` is ``exact``, ``prefix_fallback``, or ``unpriced``."""
    clean_model = str(model or "").strip().lower()
    clean_tool = str(tool or "").strip().lower()
    if clean_model:
        candidates_names = _pricing_name_candidates(clean_model)
        # Exact match across raw, provider-stripped, and effort-stripped slugs
        # (e.g. "anthropic/claude-sonnet-4-5", "gemini-4-neon-high" -> "gemini-4-neon").
        for cand_name in candidates_names:
            if cand_name in models:
                return cand_name, models[cand_name], "exact"
        # Bounded snapshot-only prefix fallback (never across '.' version bumps or variant/tier suffixes).
        candidates = sorted(
            {
                k
                for k in models
                for cand_name in candidates_names
                if _is_allowed_snapshot_prefix_match(cand_name, k)
            },
            key=len,
            reverse=True,
        )
        if candidates:
            return candidates[0], models[candidates[0]], "prefix_fallback"
    if clean_tool in models:
        return clean_tool, models[clean_tool], "exact"
    if "ollama" in clean_model or clean_tool == "ollama":
        if "ollama" in models:
            return "ollama", models["ollama"], "exact"
    return "", None, "unpriced"


def _match_pricing_model(
    models: dict[str, dict[str, Any]],
    *,
    model: str = "",
    tool: str = "",
) -> tuple[str, dict[str, Any] | None]:
    matched_key, entry, _match_type = _match_pricing_model_detail(models, model=model, tool=tool)
    return matched_key, entry


def resolve_model_pricing(
    model: str = "",
    *,
    tool: str = "",
    repo_root: Path | str | None = None,
    pricing_table: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Resolve pricing rates and match type for ``model``/``tool`` against effective pricing table."""
    table = pricing_table if pricing_table is not None else load_pricing_table(repo_root)
    models = table.get("models") if isinstance(table.get("models"), dict) else {}
    matched_key, entry, match_type = _match_pricing_model_detail(models, model=model, tool=tool)
    if entry is None:
        return {
            "priced": False,
            "matched_model": "",
            "match_type": "unpriced",
            "billing_mode": "unknown",
            "model_family": _normalize_model_family(model or tool),
            "rates": None,
        }
    return {
        "priced": True,
        "matched_model": matched_key,
        "match_type": match_type,
        "billing_mode": str(entry.get("billing_mode") or "api").strip().lower(),
        "model_family": _normalize_model_family(matched_key or model or tool),
        "rates": dict(entry),
    }


def _validate_nonneg_finite_acus(acus: Any) -> float:
    if acus is None:
        return 0.0
    if isinstance(acus, bool) or not isinstance(acus, (int, float)):
        raise ValueError("acus must be a finite non-negative number.")
    val = float(acus)
    if not math.isfinite(val) or val < 0.0:
        raise ValueError("acus must be a finite non-negative number.")
    return val


def estimate_event_cost(
    repo_root: Path | str | None = None,
    *,
    model: str = "",
    tool: str = "",
    input_tokens: int = 0,
    output_tokens: int = 0,
    cache_read_tokens: int = 0,
    cache_creation_tokens: int = 0,
    total_tokens: int = 0,
    acus: float = 0.0,
    pricing_table: dict[str, Any] | None = None,
    now_epoch: float | None = None,
) -> dict[str, Any]:
    """Estimate USD cost and ``cost_source`` from pricing overrides or fallback rates."""
    eff_acus = _validate_nonneg_finite_acus(acus)
    table = pricing_table if pricing_table is not None else load_pricing_table(repo_root)
    staleness = check_pricing_staleness(table, now_epoch=now_epoch)
    warnings: list[str] = list(staleness["warnings"])
    clean_tool = str(tool or "").strip().lower()
    models = table.get("models") if isinstance(table.get("models"), dict) else {}

    if eff_acus > 0.0 and (clean_tool == "devin" or not str(model or "").strip()):
        matched_acu_key, matched_acu_entry, acu_match_type = _match_pricing_model_detail(
            models, model=model, tool=tool
        )
        if matched_acu_entry is not None and "acu_usd" in matched_acu_entry:
            acu_rate = _nonneg_float(matched_acu_entry.get("acu_usd"))
            acu_origin = str(matched_acu_entry.get("_origin") or "default_fallback")
            acu_billing = str(matched_acu_entry.get("billing_mode") or "api").strip().lower()
        else:
            raw_rate = table.get("devin_acu_usd") if "devin_acu_usd" in table else table.get("default_acu_usd")
            acu_rate = _nonneg_float(raw_rate)
            acu_origin = str(table.get("devin_acu_origin") or "default_fallback")
            acu_billing = "api"
            acu_match_type = "exact"
        cost_usd = 0.0 if acu_billing in ("subscription", "local") else round(eff_acus * acu_rate, 6)
        uses_fb = acu_origin == "default_fallback" or staleness["is_stale"]
        if acu_origin == "default_fallback" and not staleness["uses_fallback"]:
            warnings.append("Using DEFAULT_PRICING_FALLBACK devin_acu_usd rate (cost_source='estimated_fallback').")
        if acu_match_type == "prefix_fallback":
            eff_source = "prefix_fallback"
            warnings.append(
                f"Prefix-fallback pricing: requested model {model!r} matched snapshot prefix {matched_acu_key!r} "
                f"(cost_source='prefix_fallback')."
            )
        else:
            eff_source = "estimated_fallback" if uses_fb else "user_pricing_table"
        return {
            "cost_usd": cost_usd,
            "unpriced": False,
            "cost_source": eff_source,
            "billing_mode": acu_billing,
            "matched_model": matched_acu_key or "devin-acu",
            "match_type": acu_match_type,
            "pricing_warnings": list(dict.fromkeys(warnings)),
        }

    matched_key, entry, match_type = _match_pricing_model_detail(models, model=model, tool=tool)
    if (
        entry is not None
        and matched_key == "devin"
        and eff_acus == 0.0
        and str(entry.get("billing_mode") or "api").strip().lower() == "api"
        and _nonneg_float(entry.get("input_per_1m")) == 0.0
        and _nonneg_float(entry.get("output_per_1m")) == 0.0
    ):
        entry = None
        matched_key = ""
        match_type = "unpriced"
    if entry is None:
        if eff_acus > 0.0:
            raw_rate = table.get("default_acu_usd") if "default_acu_usd" in table else table.get("devin_acu_usd")
            acu_rate = _nonneg_float(raw_rate)
            acu_origin = str(table.get("devin_acu_origin") or "default_fallback")
            uses_fb = acu_origin == "default_fallback" or staleness["is_stale"]
            return {
                "cost_usd": round(eff_acus * acu_rate, 6),
                "unpriced": False,
                "cost_source": "estimated_fallback" if uses_fb else "user_pricing_table",
                "billing_mode": "api",
                "matched_model": "devin-acu",
                "match_type": "exact",
                "pricing_warnings": list(dict.fromkeys(warnings)),
            }
        warnings.append(
            f"No pricing rate found for model={model!r} tool={tool!r}; marked unpriced (cost_usd=None, cost_source='unattributed')."
        )
        return {
            "cost_usd": None,
            "unpriced": True,
            "cost_source": "unattributed",
            "billing_mode": "unknown",
            "matched_model": "",
            "match_type": "unpriced",
            "pricing_warnings": list(dict.fromkeys(warnings)),
        }

    billing_mode = str(entry.get("billing_mode") or "api").strip().lower()
    origin = str(entry.get("_origin") or "default_fallback")
    if billing_mode in ("subscription", "local"):
        cost_usd = 0.0
    else:
        in_tok = _nonneg_int(input_tokens)
        out_tok = _nonneg_int(output_tokens)
        cache_tok = _nonneg_int(cache_read_tokens)
        cache_write_tok = _nonneg_int(cache_creation_tokens)
        tot_tok = _nonneg_int(total_tokens)
        if in_tok == 0 and out_tok == 0 and cache_tok == 0 and cache_write_tok == 0 and tot_tok > 0:
            in_tok = tot_tok
        in_rate = _nonneg_float(entry.get("input_per_1m"))
        if "cache_write_per_1m" in entry and entry.get("cache_write_per_1m") is not None:
            cache_write_rate = _nonneg_float(entry.get("cache_write_per_1m"))
        elif "claude" in matched_key.lower() or clean_tool == "claude":
            cache_write_rate = in_rate * 1.25
        else:
            cache_write_rate = in_rate
        billable_in_tok = max(0, in_tok - cache_tok) if clean_tool == "codex" else in_tok
        cost_usd = round(
            (
                billable_in_tok * in_rate
                + out_tok * _nonneg_float(entry.get("output_per_1m"))
                + cache_tok * _nonneg_float(entry.get("cache_read_per_1m"))
                + cache_write_tok * cache_write_rate
            )
            / 1_000_000.0,
            6,
        )

    uses_fallback_entry = origin == "default_fallback"
    if uses_fallback_entry and not staleness["uses_fallback"]:
        warnings.append(
            f"Model {matched_key!r} fell back to DEFAULT_PRICING_FALLBACK rates (cost_source='estimated_fallback')."
        )
    if match_type == "prefix_fallback":
        cost_source = "prefix_fallback"
        warnings.append(
            f"Prefix-fallback pricing: requested model {model!r} matched snapshot prefix {matched_key!r} "
            f"(cost_source='prefix_fallback')."
        )
    elif uses_fallback_entry or staleness["is_stale"]:
        cost_source = "estimated_fallback"
    else:
        cost_source = "user_pricing_table"

    return {
        "cost_usd": cost_usd,
        "unpriced": False,
        "cost_source": cost_source,
        "billing_mode": billing_mode,
        "matched_model": matched_key,
        "match_type": match_type,
        "pricing_warnings": list(dict.fromkeys(warnings)),
    }


def _empty_rollup() -> dict[str, Any]:
    return {
        "version": 1,
        "updated_at": "",
        "archived_events_count": 0,
        "archived_event_ids": [],
        "buckets": {},
        "summary": {
            "total_tokens": 0,
            "cache_read_tokens": 0,
            "cache_write_tokens": 0,
            "cache_denom_tokens": 0,
            "total_cost_usd": 0.0,
            "total_wall_seconds": 0.0,
            "total_acus": 0.0,
            "total_events": 0,
            "unpriced_events": 0,
            "unpriced_tokens": 0,
        },
    }


def load_finops_rollup(repo_root: Path | str) -> dict[str, Any]:
    """Load ``.eos-local/finops_rollup.json`` (returns empty structure when absent)."""
    path = finops_rollup_path(repo_root)
    if not path.is_file():
        return _empty_rollup()
    raw = path.read_text(encoding="utf-8")
    if not raw.strip():
        return _empty_rollup()
    try:
        loaded = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in {path}: {exc}") from exc
    if not isinstance(loaded, dict):
        raise ValueError(f"FinOps rollup {path} must be a JSON object, got {type(loaded).__name__}")
    buckets = loaded.get("buckets")
    archived_ids = loaded.get("archived_event_ids")
    return {
        "version": int(loaded.get("version") or 1),
        "updated_at": str(loaded.get("updated_at") or ""),
        "archived_events_count": _nonneg_int(loaded.get("archived_events_count")),
        "archived_event_ids": [str(x) for x in archived_ids] if isinstance(archived_ids, list) else [],
        "buckets": {str(k): dict(v) for k, v in buckets.items() if isinstance(v, dict)}
        if isinstance(buckets, dict)
        else {},
        "summary": dict(loaded.get("summary") or {}) if isinstance(loaded.get("summary"), dict) else _empty_rollup()["summary"],
    }


def load_archived_fingerprints(repo_root: Path | str) -> set[str]:
    """Return the set of archived ``source_fingerprint`` tokens from ``finops_rollup.json``."""
    rollup = load_finops_rollup(repo_root)
    out: set[str] = set()
    for raw in rollup.get("archived_event_ids") or []:
        if isinstance(raw, str) and raw.startswith("fp:"):
            fp = raw[3:].strip()
            if fp:
                out.add(fp)
    return out


def has_archived_fingerprint(repo_root: Path | str, source_fingerprint: str) -> bool:
    """Return True if ``source_fingerprint`` has already been archived in ``finops_rollup.json``."""
    clean_fp = str(source_fingerprint or "").strip()
    if not clean_fp:
        return False
    return clean_fp in load_archived_fingerprints(repo_root)


def _canonical_event_hash(ev: dict[str, Any]) -> str:
    raw_ep = ev.get("ts_epoch")
    eff_ts = ""
    if isinstance(raw_ep, bool) or not isinstance(raw_ep, (int, float)) or not math.isfinite(float(raw_ep)):
        eff_ep = _parse_iso_epoch(ev.get("ts"))
        eff_ts = str(ev.get("ts") or "").strip() if eff_ep is None else ""
    else:
        eff_ep = round(float(raw_ep), 6)
    payload = {
        "kind": str(ev.get("kind") or "claim").strip(),
        "card_uid": str(ev.get("card_uid") or "").strip(),
        "tokens": _nonneg_int(ev.get("tokens")),
        "input_tokens": _nonneg_int(ev.get("input_tokens")),
        "output_tokens": _nonneg_int(ev.get("output_tokens")),
        "cache_read_tokens": _nonneg_int(ev.get("cache_read_tokens")),
        "cost_usd": round(_nonneg_float(ev.get("cost_usd")), 8),
        "cost_source": str(ev.get("cost_source") or "explicit").strip().lower() or "explicit",
        "actor": str(ev.get("actor") or "").strip(),
        "tool": str(ev.get("tool") or "").strip(),
        "model": str(ev.get("model") or "").strip(),
        "model_family": str(ev.get("model_family") or "").strip(),
        "runner": str(ev.get("runner") or "").strip(),
        "wall_seconds": round(_nonneg_float(ev.get("wall_seconds")), 6),
        "stage": str(ev.get("stage") or "").strip(),
        "session_id": str(ev.get("session_id") or "").strip(),
        "claim_epoch": _nonneg_int(ev.get("claim_epoch")),
        "attempt_outcome": str(ev.get("attempt_outcome") or "active").strip().lower() or "active",
        "ts": eff_ts,
        "ts_epoch": eff_ep,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _bucket_key_for_event(ev: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    meta = {
        "card_uid": str(ev.get("card_uid") or "").strip(),
        "tool": str(ev.get("tool") or "").strip(),
        "model": str(ev.get("model") or "").strip(),
        "model_family": str(ev.get("model_family") or "").strip(),
        "runner": str(ev.get("runner") or "").strip(),
        "stage": str(ev.get("stage") or "").strip(),
        "cost_source": str(ev.get("cost_source") or "explicit").strip().lower() or "explicit",
        "attempt_outcome": str(ev.get("attempt_outcome") or "active").strip().lower() or "active",
        "actor": str(ev.get("actor") or "").strip(),
        "session_id": str(ev.get("session_id") or "").strip(),
        "claim_epoch": _nonneg_int(ev.get("claim_epoch")),
        "kind": str(ev.get("kind") or "claim").strip() or "claim",
    }
    raw_key = json.dumps(meta, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()[:24]
    return digest, meta


def archive_pruned_events(
    repo_root: Path | str,
    pruned_events: list[dict[str, Any]],
) -> dict[str, Any]:
    """Idempotently archive pruned usage ledger events into ``.eos-local/finops_rollup.json`` (0600)."""
    if not pruned_events:
        return load_finops_rollup(repo_root)

    with _finops_rollup_lock(repo_root):
        rollup = load_finops_rollup(repo_root)
        buckets: dict[str, dict[str, Any]] = dict(rollup.get("buckets") or {})
        archived_ids_list: list[str] = list(rollup.get("archived_event_ids") or [])
        seen_ids: set[str] = set(archived_ids_list)
        batch_occ: dict[str, int] = collections.Counter()
        added_count = 0

        for ev in pruned_events:
            if not isinstance(ev, dict):
                continue
            fp = str(ev.get("source_fingerprint") or "").strip()
            if fp:
                dedup_id = f"fp:{fp}"
            else:
                ev_hash = _canonical_event_hash(ev)
                occ = batch_occ[ev_hash]
                batch_occ[ev_hash] = occ + 1
                dedup_id = f"ev:{ev_hash}#{occ}"

            if dedup_id in seen_ids:
                continue
            seen_ids.add(dedup_id)
            archived_ids_list.append(dedup_id)
            added_count += 1

            b_key, meta = _bucket_key_for_event(ev)
            bucket = buckets.get(b_key)
            if bucket is None:
                bucket = {
                    **meta,
                    "tokens": 0,
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "cache_read_tokens": 0,
                    "cache_write_tokens": 0,
                    "cache_denom_tokens": 0,
                    "cost_usd": 0.0,
                    "wall_seconds": 0.0,
                    "acus": 0.0,
                    "event_count": 0,
                    "claim_count": 0,
                    "unpriced_events": 0,
                    "unpriced_tokens": 0,
                    "first_ts_epoch": None,
                    "last_ts_epoch": None,
                }
                buckets[b_key] = bucket

            ev_tok = _nonneg_int(ev.get("tokens"))
            ev_in = _nonneg_int(ev.get("input_tokens"))
            ev_out = _nonneg_int(ev.get("output_tokens"))
            ev_cache = _nonneg_int(ev.get("cache_read_tokens"))
            ev_cache_write = _nonneg_int(
                ev.get("cache_write_tokens")
                if ev.get("cache_write_tokens") is not None
                else ev.get("cache_creation_tokens")
            )
            if ev.get("cache_denom_tokens") is not None:
                ev_cache_denom = _nonneg_int(ev.get("cache_denom_tokens"))
            else:
                ev_cache_denom = compute_cache_hit_metrics(
                    str(meta.get("tool") or ""),
                    ev_in,
                    ev_cache,
                    ev_cache_write,
                )["cache_denom_tokens"]
            ev_eff_tok = ev_tok if ev_tok > 0 else (ev_in + ev_out + ev_cache)
            ev_cost = _nonneg_float(ev.get("cost_usd"))
            ev_wall = _nonneg_float(ev.get("wall_seconds"))
            ev_acus = _nonneg_float(ev.get("acus"))
            ev_ts = ev.get("ts_epoch")
            if isinstance(ev_ts, bool) or not isinstance(ev_ts, (int, float)) or not math.isfinite(float(ev_ts)):
                ev_ts = _parse_iso_epoch(ev.get("ts"))
            else:
                ev_ts = float(ev_ts)

            bucket["tokens"] = _nonneg_int(bucket.get("tokens")) + ev_tok
            bucket["input_tokens"] = _nonneg_int(bucket.get("input_tokens")) + ev_in
            bucket["output_tokens"] = _nonneg_int(bucket.get("output_tokens")) + ev_out
            bucket["cache_read_tokens"] = _nonneg_int(bucket.get("cache_read_tokens")) + ev_cache
            bucket["cache_write_tokens"] = _nonneg_int(bucket.get("cache_write_tokens")) + ev_cache_write
            bucket["cache_denom_tokens"] = _nonneg_int(bucket.get("cache_denom_tokens")) + ev_cache_denom
            bucket["cost_usd"] = round(_nonneg_float(bucket.get("cost_usd")) + ev_cost, 6)
            bucket["wall_seconds"] = round(_nonneg_float(bucket.get("wall_seconds")) + ev_wall, 6)
            bucket["acus"] = round(_nonneg_float(bucket.get("acus")) + ev_acus, 6)
            bucket["event_count"] = _nonneg_int(bucket.get("event_count")) + 1
            if _event_is_unpriced(ev) and ev_eff_tok > 0:
                bucket["unpriced_events"] = _nonneg_int(bucket.get("unpriced_events")) + 1
                bucket["unpriced_tokens"] = _nonneg_int(bucket.get("unpriced_tokens")) + ev_eff_tok
            if str(meta["kind"]).lower() == "claim":
                bucket["claim_count"] = _nonneg_int(bucket.get("claim_count")) + 1
            if ev_ts is not None:
                prev_first = bucket.get("first_ts_epoch")
                prev_last = bucket.get("last_ts_epoch")
                bucket["first_ts_epoch"] = ev_ts if prev_first is None else min(float(prev_first), ev_ts)
                bucket["last_ts_epoch"] = ev_ts if prev_last is None else max(float(prev_last), ev_ts)

        if added_count > 0 or not finops_rollup_path(repo_root).is_file():
            total_tokens = sum(_nonneg_int(b.get("tokens")) for b in buckets.values())
            total_cache_read = sum(_nonneg_int(b.get("cache_read_tokens")) for b in buckets.values())
            total_cache_write = sum(_nonneg_int(b.get("cache_write_tokens")) for b in buckets.values())
            total_cache_denom = sum(
                _nonneg_int(b.get("cache_denom_tokens"))
                if b.get("cache_denom_tokens") is not None
                else compute_cache_hit_metrics(
                    str(b.get("tool") or ""),
                    _nonneg_int(b.get("input_tokens")),
                    _nonneg_int(b.get("cache_read_tokens")),
                    _nonneg_int(b.get("cache_write_tokens") if b.get("cache_write_tokens") is not None else b.get("cache_creation_tokens")),
                )["cache_denom_tokens"]
                for b in buckets.values()
            )
            total_cost = round(sum(_nonneg_float(b.get("cost_usd")) for b in buckets.values()), 6)
            total_wall = round(sum(_nonneg_float(b.get("wall_seconds")) for b in buckets.values()), 6)
            total_acus = round(sum(_nonneg_float(b.get("acus")) for b in buckets.values()), 6)
            total_events = sum(_nonneg_int(b.get("event_count")) for b in buckets.values())
            total_unpriced_events = sum(_nonneg_int(b.get("unpriced_events")) for b in buckets.values())
            total_unpriced_tokens = sum(_nonneg_int(b.get("unpriced_tokens")) for b in buckets.values())
            rollup_out = {
                "version": 1,
                "updated_at": _utc_iso(),
                "archived_events_count": _nonneg_int(rollup.get("archived_events_count")) + added_count,
                "archived_event_ids": archived_ids_list,
                "buckets": buckets,
                "summary": {
                    "total_tokens": total_tokens,
                    "cache_read_tokens": total_cache_read,
                    "cache_write_tokens": total_cache_write,
                    "cache_denom_tokens": total_cache_denom,
                    "total_cost_usd": total_cost,
                    "total_wall_seconds": total_wall,
                    "total_acus": total_acus,
                    "total_events": total_events,
                    "unpriced_events": total_unpriced_events,
                    "unpriced_tokens": total_unpriced_tokens,
                },
            }
            _write_json_0600(finops_rollup_path(repo_root), rollup_out)
            return rollup_out
        return rollup


def _infer_stage_from_card_id(card_id_or_uid: str) -> str:
    tail = card_id_or_uid.rsplit("/", 1)[-1].strip()
    m = _CARD_ID_STAGE_RE.match(tail)
    return m.group(1).upper() if m else ""


def _parse_card_history(body: str) -> list[dict[str, str]]:
    lines = str(body or "").splitlines()
    start = next((i for i, ln in enumerate(lines) if _HISTORY_HEADING_RE.match(ln.strip())), None)
    if start is None:
        return []
    entries: list[dict[str, str]] = []
    for ln in lines[start + 1 :]:
        if _ANY_H2_RE.match(ln):
            break
        m = _HISTORY_LINE_RE.match(ln)
        if not m:
            continue
        ts_raw = m.group(1).strip()
        entries.append({"ts": ts_raw, "text": m.group(2).strip()})
    return entries


def _card_has_verify_receipt(
    status: str,
    evidence_list: list[str],
    evidence_hashes: dict[str, str],
    body: str,
) -> bool:
    if status != "done":
        return False
    if evidence_hashes:
        return True
    if any("verify" in str(ev).lower() for ev in evidence_list):
        return True
    if "verified via" in str(body or "").lower():
        return True
    return False


def _compute_card_cycle_seconds(
    fm: dict[str, Any],
    history: list[dict[str, str]],
) -> float | None:
    raw_tel = fm.get("telemetry") if isinstance(fm.get("telemetry"), dict) else {}
    yaml_wall = _nonneg_float(
        raw_tel.get("wall_clock_seconds") if "wall_clock_seconds" in raw_tel else fm.get("wall_clock_seconds")
    )
    if yaml_wall > 0.0:
        return round(yaml_wall, 3)

    start_epoch: float | None = None
    for key in ("claimed_at", "started_at", "started"):
        ep = _parse_iso_epoch(fm.get(key))
        if ep is not None:
            start_epoch = ep
            break
    if start_epoch is None:
        for h in history:
            txt = h["text"].lower()
            if "in_progress" in txt or "claimed" in txt:
                ep = _parse_iso_epoch(h["ts"])
                if ep is not None:
                    start_epoch = ep
                    break

    end_epoch: float | None = None
    for key in ("completed_at", "completed", "done_at"):
        ep = _parse_iso_epoch(fm.get(key))
        if ep is not None:
            end_epoch = ep
            break
    if end_epoch is None and str(fm.get("status") or "").strip().lower() == "done":
        for h in reversed(history):
            if re.search(r"(?:→|->)\s*done\b", h["text"], re.IGNORECASE):
                ep = _parse_iso_epoch(h["ts"])
                if ep is not None:
                    end_epoch = ep
                    break
    if end_epoch is None and str(fm.get("status") or "").strip().lower() == "done":
        for key in ("updated_at", "updated"):
            ep = _parse_iso_epoch(fm.get(key))
            if ep is not None:
                end_epoch = ep
                break

    if start_epoch is not None and end_epoch is not None and end_epoch > start_epoch:
        return round(end_epoch - start_epoch, 3)
    return None


def _collect_repo_cards(root: Path) -> dict[str, Any]:
    policy = cns_privacy.load_privacy_policy(root)
    configured_streams = cns_privacy._load_all_configured_streams(root)
    epic_dirs = cns_privacy._discover_epic_dirs_for_privacy(root, configured_streams, policy)
    if any((root / m / "EPIC.md").is_file() and (root / m / "work").is_dir() for m in ("_cns", "_eos")):
        res_root = root.resolve()
        if res_root not in epic_dirs:
            epic_dirs.append(res_root)

    cards_by_uid: dict[str, dict[str, Any]] = {}
    alias_to_uid: dict[str, str] = {}
    bare_hits: dict[str, list[str]] = collections.defaultdict(list)
    private_epics: set[str] = set()

    for ep_dir in epic_dirs:
        work_dir = cns_config.resolve_epic_meta_dir(ep_dir) / "work"
        if not work_dir.is_dir():
            continue
        epic_dir_id = ep_dir.name
        try:
            logical_epic = cns_config.epic_display_name(ep_dir)
        except Exception:  # noqa: BLE001
            logical_epic = epic_dir_id
        epic_private = cns_privacy.is_epic_in_private_stream(root, ep_dir)
        if epic_private:
            private_epics.add(epic_dir_id)
            private_epics.add(logical_epic)

        for md_path in sorted(work_dir.glob("*.md")):
            if md_path.is_symlink():
                continue
            fm, body = cns_privacy._split_card_front_matter(md_path)
            card_id = str(fm.get("id") or md_path.stem).strip()
            uid = f"{epic_dir_id}/{card_id}"
            logical_uid = f"{logical_epic}/{card_id}"
            status = str(fm.get("status") or "todo").strip().lower()
            stage = str(fm.get("stage") or "").strip().upper() or _infer_stage_from_card_id(card_id)
            raw_ev = fm.get("evidence")
            evidence_list = [str(x) for x in raw_ev] if isinstance(raw_ev, list) else []
            raw_eh = fm.get("evidence_hashes")
            evidence_hashes = (
                {str(k): str(v) for k, v in raw_eh.items() if str(k).strip() and str(v).strip()}
                if isinstance(raw_eh, dict)
                else {}
            )
            history = _parse_card_history(body)
            history_has_rework = any(
                any(tok in h["text"].lower() for tok in ("reclaim", "rewind", "reopen", "verify_fail"))
                or bool(re.search(r"verified via.*:\s*(?:FAIL|TIMEOUT)\b", h["text"], re.IGNORECASE))
                for h in history
            )
            history_retry_stalls = sum(
                1 for h in history if ("retry-loop" in h["text"].lower() or "retry_loop" in h["text"].lower())
            )
            is_private = bool(
                epic_private
                or str(fm.get("visibility") or "").strip().lower() == "private"
                or cns_privacy.card_matches_private_policy(card_meta=fm, policy=policy, repo_root=root)
            )
            writer_tool = str(fm.get("writer_tool") or fm.get("session_tool") or "").strip()
            writer_model = str(fm.get("writer_model") or "").strip()
            writer_fam = str(fm.get("writer_model_family") or "").strip()
            if not writer_fam and (writer_model or writer_tool):
                writer_fam = _normalize_model_family(writer_model or writer_tool)
            auditor_fam = str(fm.get("auditor_model_family") or "").strip()
            card_agent = str(fm.get("agent") or fm.get("completed_by") or "").strip()
            card_sids = tuple(
                dict.fromkeys(
                    s
                    for s in (
                        str(fm.get("session_id") or "").strip(),
                        str(fm.get("claimed_session_id") or "").strip(),
                    )
                    if s
                )
            )

            rec = {
                "uid": uid,
                "logical_uid": logical_uid,
                "card_id": card_id,
                "epic_id": epic_dir_id,
                "logical_epic_id": logical_epic,
                "status": status,
                "stage": stage,
                "card_verified_done": _card_has_verify_receipt(status, evidence_list, evidence_hashes, body),
                "is_private": is_private,
                "cycle_seconds": _compute_card_cycle_seconds(fm, history),
                "history_has_rework": history_has_rework,
                "history_retry_stalls": history_retry_stalls,
                "writer_tool": writer_tool,
                "writer_model": writer_model,
                "writer_model_family": writer_fam,
                "auditor_model_family": auditor_fam,
                "agent": card_agent,
                "session_ids": card_sids,
                "claim_epoch": _nonneg_int(fm.get("claim_epoch")),
                "_fm": dict(fm),
                "_history": history,
                "_epic_dir": ep_dir,
            }
            cards_by_uid[uid] = rec
            alias_to_uid[uid] = uid
            alias_to_uid[logical_uid] = uid
            bare_hits[card_id].append(uid)

    for cid, uids in bare_hits.items():
        if len(uids) == 1:
            alias_to_uid.setdefault(cid, uids[0])

    return {
        "cards_by_uid": cards_by_uid,
        "alias_to_uid": alias_to_uid,
        "private_epics": private_epics,
        "policy": policy,
    }


def _matches_filters(
    raw_card_uid: str,
    card: dict[str, Any] | None,
    *,
    epic_filter: str | None,
    card_filter: str | None,
) -> bool:
    if epic_filter:
        ef = str(epic_filter).strip()
        if card is not None:
            if ef not in (card["epic_id"], card["logical_epic_id"]):
                return False
        else:
            ev_ep = raw_card_uid.split("/", 1)[0].strip() if "/" in raw_card_uid else ""
            if ev_ep != ef:
                return False
    if card_filter:
        cf = str(card_filter).strip()
        if card is not None:
            if cf not in (card["uid"], card["logical_uid"], card["card_id"]):
                return False
        else:
            ev_cid = raw_card_uid.rsplit("/", 1)[-1].strip() if raw_card_uid else ""
            if cf not in (raw_card_uid, ev_cid):
                return False
    return True


def _infer_event_is_private(
    raw_card_uid: str,
    card: dict[str, Any] | None,
    private_epics: set[str],
    policy: dict[str, Any],
) -> bool:
    if card is not None:
        return bool(card["is_private"])
    if not raw_card_uid:
        return False
    if ".cns-local" in raw_card_uid.lower() or ".eos-local" in raw_card_uid.lower() or "private" in raw_card_uid.lower():
        return True
    ep_part = raw_card_uid.split("/", 1)[0].strip() if "/" in raw_card_uid else ""
    if ep_part and ep_part in private_epics:
        return True
    if ep_part and cns_privacy.card_matches_private_policy(stream_id=ep_part, policy=policy):
        return True
    return False


def _combine_rollup_and_ledger_records(repo_root: Path) -> tuple[list[dict[str, Any]], int, int]:
    rollup = load_finops_rollup(repo_root)
    ledger = cns_device.load_usage_ledger(repo_root)
    archived_fps = {
        str(x)[3:]
        for x in (rollup.get("archived_event_ids") or [])
        if isinstance(x, str) and x.startswith("fp:")
    }

    records: list[dict[str, Any]] = []
    archived_count = _nonneg_int(rollup.get("archived_events_count"))
    for bucket in (rollup.get("buckets") or {}).values():
        if not isinstance(bucket, dict):
            continue
        ev_count = max(1, _nonneg_int(bucket.get("event_count")))
        tokens = _nonneg_int(bucket.get("tokens"))
        in_tok = _nonneg_int(bucket.get("input_tokens"))
        out_tok = _nonneg_int(bucket.get("output_tokens"))
        cache_tok = _nonneg_int(bucket.get("cache_read_tokens"))
        cache_write_tok = _nonneg_int(
            bucket.get("cache_write_tokens")
            if bucket.get("cache_write_tokens") is not None
            else bucket.get("cache_creation_tokens")
        )
        raw_denom = bucket.get("cache_denom_tokens")
        b_tool = str(bucket.get("tool") or "").strip()
        eff_tok = tokens if tokens > 0 else (in_tok + out_tok + cache_tok)
        b_cs = str(bucket.get("cost_source") or "explicit").strip().lower() or "explicit"
        b_cost_raw = bucket.get("cost_usd")
        b_cost = _nonneg_float(b_cost_raw)
        b_acus = _nonneg_float(bucket.get("acus"))
        b_unpriced_events = _nonneg_int(bucket.get("unpriced_events"))
        b_unpriced_tokens = _nonneg_int(bucket.get("unpriced_tokens"))
        b_unpriced = bool(bucket.get("unpriced") is True) or b_unpriced_events > 0 or (
            b_cs == "unattributed" and b_cost <= 0.0 and b_acus <= 0.0
        ) or (b_cost_raw is None and b_acus <= 0.0)
        if b_unpriced and eff_tok > 0 and b_unpriced_events == 0:
            b_unpriced_events = ev_count
            b_unpriced_tokens = eff_tok
        records.append({
            "card_uid": str(bucket.get("card_uid") or "").strip(),
            "tool": b_tool,
            "model": str(bucket.get("model") or "").strip(),
            "model_family": str(bucket.get("model_family") or "").strip(),
            "runner": str(bucket.get("runner") or "").strip(),
            "stage": str(bucket.get("stage") or "").strip(),
            "cost_source": b_cs,
            "attempt_outcome": str(bucket.get("attempt_outcome") or "active").strip().lower() or "active",
            "actor": str(bucket.get("actor") or "").strip(),
            "session_id": str(bucket.get("session_id") or "").strip(),
            "claim_epoch": _nonneg_int(bucket.get("claim_epoch")),
            "kind": str(bucket.get("kind") or "claim").strip().lower() or "claim",
            "tokens": eff_tok,
            "input_tokens": in_tok,
            "output_tokens": out_tok,
            "cache_read_tokens": cache_tok,
            "cache_write_tokens": cache_write_tok,
            "cache_denom_tokens": _nonneg_int(raw_denom) if raw_denom is not None else None,
            "cost_usd": None if b_unpriced else b_cost,
            "unpriced": b_unpriced,
            "unpriced_events": b_unpriced_events,
            "unpriced_tokens": b_unpriced_tokens,
            "wall_seconds": _nonneg_float(bucket.get("wall_seconds")),
            "acus": b_acus,
            "event_count": ev_count,
            "claim_count": _nonneg_int(bucket.get("claim_count")),
            "ts_epoch": bucket.get("last_ts_epoch") if bucket.get("last_ts_epoch") is not None else 0.0,
        })

    live_events = ledger.get("events") or []
    live_count = 0
    for ev in live_events:
        if not isinstance(ev, dict):
            continue
        fp = str(ev.get("source_fingerprint") or "").strip()
        if fp and fp in archived_fps:
            continue
        live_count += 1
        tokens = _nonneg_int(ev.get("tokens"))
        in_tok = _nonneg_int(ev.get("input_tokens"))
        out_tok = _nonneg_int(ev.get("output_tokens"))
        cache_tok = _nonneg_int(ev.get("cache_read_tokens"))
        cache_write_tok = _nonneg_int(
            ev.get("cache_write_tokens")
            if ev.get("cache_write_tokens") is not None
            else ev.get("cache_creation_tokens")
        )
        raw_denom = ev.get("cache_denom_tokens")
        eff_tok = tokens if tokens > 0 else (in_tok + out_tok + cache_tok)
        kind = str(ev.get("kind") or "claim").strip().lower() or "claim"
        ts_ep = ev.get("ts_epoch")
        if isinstance(ts_ep, bool) or not isinstance(ts_ep, (int, float)) or not math.isfinite(float(ts_ep)):
            ts_ep = _parse_iso_epoch(ev.get("ts")) or 0.0
        ev_cs = str(ev.get("cost_source") or "explicit").strip().lower() or "explicit"
        ev_cost_raw = ev.get("cost_usd")
        ev_cost = _nonneg_float(ev_cost_raw)
        ev_acus = _nonneg_float(ev.get("acus"))
        ev_unpriced = _event_is_unpriced({**ev, "cost_source": ev_cs, "tokens": eff_tok})
        records.append({
            "card_uid": str(ev.get("card_uid") or "").strip(),
            "tool": str(ev.get("tool") or "").strip(),
            "model": str(ev.get("model") or "").strip(),
            "model_family": str(ev.get("model_family") or "").strip(),
            "runner": str(ev.get("runner") or "").strip(),
            "stage": str(ev.get("stage") or "").strip(),
            "cost_source": ev_cs,
            "attempt_outcome": str(ev.get("attempt_outcome") or "active").strip().lower() or "active",
            "actor": str(ev.get("actor") or "").strip(),
            "session_id": str(ev.get("session_id") or "").strip(),
            "claim_epoch": _nonneg_int(ev.get("claim_epoch")),
            "kind": kind,
            "tokens": eff_tok,
            "input_tokens": in_tok,
            "output_tokens": out_tok,
            "cache_read_tokens": cache_tok,
            "cache_write_tokens": cache_write_tok,
            "cache_denom_tokens": _nonneg_int(raw_denom) if raw_denom is not None else None,
            "cost_usd": None if ev_unpriced else ev_cost,
            "unpriced": ev_unpriced,
            "unpriced_events": 1 if (ev_unpriced and eff_tok > 0) else 0,
            "unpriced_tokens": eff_tok if (ev_unpriced and eff_tok > 0) else 0,
            "wall_seconds": _nonneg_float(ev.get("wall_seconds")),
            "acus": ev_acus,
            "event_count": 1,
            "claim_count": 1 if kind == "claim" else 0,
            "ts_epoch": float(ts_ep),
        })

    return records, archived_count, live_count


def _resolve_event_group(rec: dict[str, Any], card: dict[str, Any] | None) -> tuple[str, str, str]:
    raw_tool = str(rec["tool"] or "").strip()
    if raw_tool.lower() == "unknown":
        raw_tool = ""
    raw_model = str(rec["model"] or "").strip()
    if raw_model.lower() == "unknown":
        raw_model = ""
    same_writer_tool = bool(
        card is not None and (not raw_tool or not card["writer_tool"] or raw_tool == card["writer_tool"])
    )
    tool = raw_tool or (card["writer_tool"] if card else "") or "unknown"
    model = raw_model or (card["writer_model"] if (card and same_writer_tool) else "") or "unknown"
    family = str(rec["model_family"] or "").strip()
    if family.lower() == "unknown":
        family = ""
    if not family:
        if model != "unknown":
            family = _normalize_model_family(model)
        elif tool != "unknown":
            family = _normalize_model_family(tool)
        elif card and same_writer_tool and card["writer_model_family"]:
            family = card["writer_model_family"]
        else:
            family = "unknown"
    return (tool, model, family)


def _event_is_unpriced(rec: dict[str, Any]) -> bool:
    """True when an event has no valid priced cost rate (explicitly unpriced or unattributed zero-cost)."""
    if rec.get("unpriced") is True:
        return True
    cs = str(rec.get("cost_source") or "").strip().lower()
    raw_cost = rec.get("cost_usd")
    has_pos_cost = _nonneg_float(raw_cost) > 0.0
    has_pos_acus = _nonneg_float(rec.get("acus")) > 0.0
    if raw_cost is None and not has_pos_acus:
        return True
    if cs == "unattributed" and not has_pos_cost and not has_pos_acus:
        return True
    return False


def _event_has_cost_telemetry(rec: dict[str, Any]) -> bool:
    """True when an event carries priced token, USD, or ACU telemetry (unpriced/zero-telemetry events return False)."""
    if _event_is_unpriced(rec):
        return False
    return bool(
        _nonneg_int(rec.get("tokens")) > 0
        or _nonneg_float(rec.get("cost_usd")) > 0.0
        or _nonneg_float(rec.get("acus")) > 0.0
    )


def summarize_unpriced_and_prefix_models(repo_root: Path | str) -> dict[str, Any]:
    """Summarize unpriced token events and prefix-fallback events across rollup and live ledger.

    Re-evaluates historical unpriced or ``prefix_fallback`` records against the current
    effective pricing table so models newly added to ``DEFAULT_PRICING_FALLBACK`` or
    ``pricing.json`` (or newly normalized effort variants) do not trigger stale warnings.
    """
    root = Path(repo_root).expanduser().resolve()
    records, _, _ = _combine_rollup_and_ledger_records(root)
    table = load_pricing_table(root)
    models = table.get("models") if isinstance(table.get("models"), dict) else {}
    unpriced_models: set[str] = set()
    prefix_fallback_models: set[str] = set()
    unpriced_events = 0
    unpriced_tokens = 0
    prefix_fallback_events = 0

    for rec in records:
        ev_tok = _nonneg_int(rec.get("tokens"))
        ev_cnt = max(1, _nonneg_int(rec.get("event_count")))
        cs = str(rec.get("cost_source") or "").strip().lower()
        raw_model = str(rec.get("model") or "").strip()
        raw_tool = str(rec.get("tool") or "").strip()
        model_label = raw_model or raw_tool or "unknown"
        is_unpriced = _event_is_unpriced(rec) and ev_tok > 0
        if is_unpriced or cs == "prefix_fallback":
            _mk, _entry, live_match = _match_pricing_model_detail(
                models,
                model=raw_model,
                tool=raw_tool,
            )
            if is_unpriced:
                if live_match == "unpriced":
                    unpriced_events += _nonneg_int(rec.get("unpriced_events")) or ev_cnt
                    unpriced_tokens += _nonneg_int(rec.get("unpriced_tokens")) or ev_tok
                    unpriced_models.add(model_label)
                elif live_match == "prefix_fallback":
                    prefix_fallback_events += ev_cnt
                    prefix_fallback_models.add(model_label)
            elif cs == "prefix_fallback" and live_match != "exact":
                prefix_fallback_events += ev_cnt
                prefix_fallback_models.add(model_label)

    return {
        "unpriced_models": sorted(unpriced_models),
        "prefix_fallback_models": sorted(prefix_fallback_models),
        "unpriced_events": unpriced_events,
        "unpriced_tokens": unpriced_tokens,
        "prefix_fallback_events": prefix_fallback_events,
    }


def reprice_unpriced_records(
    repo_root: Path | str,
    *,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Re-price historical unpriced or stale ``prefix_fallback`` ledger/rollup records using current rates."""
    root = Path(repo_root).expanduser().resolve()
    table = load_pricing_table(root)
    repriced_events = 0
    repriced_buckets = 0
    repriced_models: set[str] = set()

    ledger_p = cns_device.usage_ledger_path(root)
    if ledger_p.is_file() and not ledger_p.is_symlink():
        with cns_device._usage_ledger_lock(root):
            ledger = cns_device.load_usage_ledger(root)
            events = ledger.get("events") or []
            changed_ledger = False
            for ev in events:
                if not isinstance(ev, dict):
                    continue
                ev_tok = _nonneg_int(ev.get("tokens"))
                in_tok = _nonneg_int(ev.get("input_tokens"))
                out_tok = _nonneg_int(ev.get("output_tokens"))
                cache_tok = _nonneg_int(ev.get("cache_read_tokens"))
                cache_write_tok = _nonneg_int(ev.get("cache_creation_tokens"))
                eff_tok = ev_tok if ev_tok > 0 else (in_tok + out_tok + cache_tok)
                ev_acus = _nonneg_float(ev.get("acus"))
                if eff_tok <= 0 and ev_acus <= 0.0:
                    continue
                ev_cs = str(ev.get("cost_source") or "").strip().lower()
                was_unpriced = _event_is_unpriced({**ev, "tokens": eff_tok})
                if not (was_unpriced or ev_cs == "prefix_fallback"):
                    continue
                raw_model = str(ev.get("model") or "").strip()
                raw_tool = str(ev.get("tool") or "").strip()
                est = estimate_event_cost(
                    root,
                    model=raw_model,
                    tool=raw_tool,
                    input_tokens=in_tok,
                    output_tokens=out_tok,
                    cache_read_tokens=cache_tok,
                    cache_creation_tokens=cache_write_tok,
                    total_tokens=eff_tok,
                    acus=ev_acus,
                    pricing_table=table,
                )
                if est["unpriced"]:
                    continue
                if not was_unpriced and ev_cs == "prefix_fallback" and est["cost_source"] == "prefix_fallback":
                    continue
                ev["cost_usd"] = est["cost_usd"]
                ev["cost_source"] = est["cost_source"]
                if "unpriced" in ev:
                    ev["unpriced"] = False
                repriced_events += 1
                repriced_models.add(raw_model or raw_tool or "unknown")
                changed_ledger = True
            if changed_ledger and not dry_run:
                cns_device._write_ledger_atomically(ledger_p, ledger)

    rollup_p = finops_rollup_path(root)
    if rollup_p.is_file() and not rollup_p.is_symlink():
        with _finops_rollup_lock(root):
            rollup = load_finops_rollup(root)
            buckets = rollup.get("buckets") or {}
            changed_rollup = False
            for bucket in buckets.values():
                if not isinstance(bucket, dict):
                    continue
                b_tok = _nonneg_int(bucket.get("tokens"))
                in_tok = _nonneg_int(bucket.get("input_tokens"))
                out_tok = _nonneg_int(bucket.get("output_tokens"))
                cache_tok = _nonneg_int(bucket.get("cache_read_tokens"))
                cache_write_tok = _nonneg_int(bucket.get("cache_creation_tokens"))
                eff_tok = b_tok if b_tok > 0 else (in_tok + out_tok + cache_tok)
                b_acus = _nonneg_float(bucket.get("acus"))
                if eff_tok <= 0 and b_acus <= 0.0:
                    continue
                b_cs = str(bucket.get("cost_source") or "").strip().lower()
                b_unpriced = bool(bucket.get("unpriced") is True) or _nonneg_int(bucket.get("unpriced_events")) > 0 or (
                    b_cs == "unattributed" and _nonneg_float(bucket.get("cost_usd")) <= 0.0 and b_acus <= 0.0
                ) or (bucket.get("cost_usd") is None and b_acus <= 0.0)
                if not (b_unpriced or b_cs == "prefix_fallback"):
                    continue
                raw_model = str(bucket.get("model") or "").strip()
                raw_tool = str(bucket.get("tool") or "").strip()
                est = estimate_event_cost(
                    root,
                    model=raw_model,
                    tool=raw_tool,
                    input_tokens=in_tok,
                    output_tokens=out_tok,
                    cache_read_tokens=cache_tok,
                    cache_creation_tokens=cache_write_tok,
                    total_tokens=eff_tok,
                    acus=b_acus,
                    pricing_table=table,
                )
                if est["unpriced"]:
                    continue
                if not b_unpriced and b_cs == "prefix_fallback" and est["cost_source"] == "prefix_fallback":
                    continue
                bucket["cost_usd"] = est["cost_usd"]
                bucket["cost_source"] = est["cost_source"]
                bucket["unpriced"] = False
                bucket["unpriced_events"] = 0
                bucket["unpriced_tokens"] = 0
                repriced_buckets += 1
                repriced_models.add(raw_model or raw_tool or "unknown")
                changed_rollup = True
            if changed_rollup and not dry_run:
                rollup["updated_at"] = _utc_iso()
                rollup["summary"] = {
                    "total_tokens": sum(_nonneg_int(b.get("tokens")) for b in buckets.values()),
                    "cache_read_tokens": sum(_nonneg_int(b.get("cache_read_tokens")) for b in buckets.values()),
                    "cache_write_tokens": sum(_nonneg_int(b.get("cache_write_tokens")) for b in buckets.values()),
                    "cache_denom_tokens": sum(
                        _nonneg_int(b.get("cache_denom_tokens"))
                        if b.get("cache_denom_tokens") is not None
                        else compute_cache_hit_metrics(
                            str(b.get("tool") or ""),
                            _nonneg_int(b.get("input_tokens")),
                            _nonneg_int(b.get("cache_read_tokens")),
                            _nonneg_int(b.get("cache_write_tokens") if b.get("cache_write_tokens") is not None else b.get("cache_creation_tokens")),
                        )["cache_denom_tokens"]
                        for b in buckets.values()
                    ),
                    "total_cost_usd": round(sum(_nonneg_float(b.get("cost_usd")) for b in buckets.values()), 6),
                    "total_wall_seconds": round(sum(_nonneg_float(b.get("wall_seconds")) for b in buckets.values()), 6),
                    "total_acus": round(sum(_nonneg_float(b.get("acus")) for b in buckets.values()), 6),
                    "total_events": sum(_nonneg_int(b.get("event_count")) for b in buckets.values()),
                    "unpriced_events": sum(_nonneg_int(b.get("unpriced_events")) for b in buckets.values()),
                    "unpriced_tokens": sum(_nonneg_int(b.get("unpriced_tokens")) for b in buckets.values()),
                }
                _write_json_0600(rollup_p, rollup)

    return {
        "repriced_events": repriced_events,
        "repriced_buckets": repriced_buckets,
        "repriced_models": sorted(repriced_models),
        "dry_run": dry_run,
    }


def _resolve_event_stage(rec: dict[str, Any], card: dict[str, Any] | None, raw_uid: str) -> str:
    """Resolve an event's stage; legacy lifecycle-marker stages defer to the card's real stage."""
    raw_stage = str(rec.get("stage") or "").strip().upper()
    card_stage = (card["stage"] if card else "") or _infer_stage_from_card_id(raw_uid)
    if raw_stage and raw_stage not in LIFECYCLE_MARKER_STAGES:
        return raw_stage
    return card_stage or raw_stage


def _hash_session_id_short(raw_sid: str) -> str:
    clean = str(raw_sid or "").strip()
    if not clean:
        return ""
    return hashlib.sha256(clean.encode("utf-8")).hexdigest()[:16]


def _parse_history_ts_with_precision(raw: str) -> tuple[float | None, bool]:
    s = str(raw or "").strip()
    ep = _parse_iso_epoch(s)
    if ep is None:
        return None, False
    is_minute = bool(
        re.match(
            r"^\d{4}-\d{2}-\d{2}[T\s]\d{1,2}:\d{2}(?:\s*(?:ET|EST|EDT|UTC))?$",
            s,
            re.IGNORECASE,
        )
    )
    return ep, is_minute


def _parse_started_with_et_fallback(raw: str) -> tuple[float | None, bool]:
    s = str(raw or "").strip()
    if not s:
        return None, False
    if re.match(r"^\d{4}-\d{2}-\d{2}[T\s]\d{1,2}:\d{2}$", s):
        return _parse_history_ts_with_precision(f"{s} ET")
    return _parse_history_ts_with_precision(s)


_HIST_AGENT_ASSIGNED_RE = re.compile(
    r"agent\s+([^\s;]+)\s+(?:assigned|replaced\s+by\s+([^\s;]+))",
    re.IGNORECASE,
)
_HIST_STARTED_RE = re.compile(r"\(started\s+(\d{4}-\d{2}-\d{2}(?:[T\s]\d{1,2}:\d{2}(?::\d{2})?)?)\)", re.IGNORECASE)


def build_card_claim_window_index(
    repo_root: Path | str,
    *,
    card_index: dict[str, Any] | None = None,
    ledger_events: Sequence[dict[str, Any]] | None = None,
    presence_rows: Sequence[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Build a deterministic card session + claim-window attribution index.

    Windows are stored as dicts (and ``claim_windows`` tuples
    ``(card_uid, start_ts, end_ts, session_id, agent)``) derived from card YAML,
    append-only ``## History`` transitions, board presence, and ledger claim/done events.
    """
    root = Path(repo_root).expanduser().resolve()
    c_idx = card_index if card_index is not None else _collect_repo_cards(root)
    cards_by_uid: dict[str, dict[str, Any]] = c_idx.get("cards_by_uid") or {}
    alias_to_uid: dict[str, str] = c_idx.get("alias_to_uid") or {}

    if ledger_events is None:
        try:
            ledger_events = list(cns_device.load_usage_ledger(root).get("events") or [])
        except Exception:  # noqa: BLE001
            ledger_events = []

    if presence_rows is None:
        try:
            import cns_board
        except ImportError:  # pragma: no cover - package-relative fallback
            try:
                from . import cns_board
            except ImportError:
                cns_board = None  # type: ignore[assignment]
        if cns_board is not None:
            try:
                presence_rows = list(cns_board.list_presence(root, include_inactive=True) or [])
            except Exception:  # noqa: BLE001
                presence_rows = []
        else:
            presence_rows = []

    sid_to_uids: dict[str, set[str]] = collections.defaultdict(set)
    hashed_sid_to_uids: dict[str, set[str]] = collections.defaultdict(set)
    sid_to_actors: dict[str, set[str]] = collections.defaultdict(set)
    uid_meta: dict[str, dict[str, Any]] = {}
    windows: list[dict[str, Any]] = []

    def _add_sid(sid: str, uid: str, actor: str = "") -> None:
        clean_sid = str(sid or "").strip()
        if not clean_sid or not uid:
            return
        sid_to_uids[clean_sid].add(uid)
        h_sid = _hash_session_id_short(clean_sid)
        if h_sid:
            hashed_sid_to_uids[h_sid].add(uid)
        if actor:
            sid_to_actors[clean_sid].add(actor)
            if h_sid:
                sid_to_actors[h_sid].add(actor)

    ledger_by_uid: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for ev in ledger_events:
        if not isinstance(ev, dict):
            continue
        raw_c = str(ev.get("card_uid") or "").strip()
        if not raw_c:
            continue
        canon_c = alias_to_uid.get(raw_c, raw_c if raw_c in cards_by_uid else "")
        if not canon_c and "/" in raw_c:
            tail = raw_c.rsplit("/", 1)[-1].strip()
            canon_c = alias_to_uid.get(tail, raw_c)
        if canon_c:
            ledger_by_uid[canon_c].append(ev)
            ev_sid = str(ev.get("session_id") or "").strip()
            ev_actor = str(ev.get("actor") or "").strip()
            if ev_sid and canon_c in cards_by_uid:
                _add_sid(ev_sid, canon_c, actor=ev_actor)

    for uid, card in sorted(cards_by_uid.items()):
        fm = card.get("_fm") if isinstance(card.get("_fm"), dict) else {}
        history = card.get("_history") if isinstance(card.get("_history"), list) else []
        card_agent = str(card.get("agent") or fm.get("agent") or fm.get("completed_by") or "").strip()
        card_tool = str(card.get("writer_tool") or fm.get("session_tool") or "").strip().lower()
        card_sids = list(card.get("session_ids") or ())
        primary_sid = card_sids[0] if len(card_sids) == 1 else ""
        uid_meta[uid] = {
            "stage": str(card.get("stage") or "").strip().upper(),
            "actor": card_agent,
            "tool": card_tool,
            "claim_epoch": _nonneg_int(card.get("claim_epoch") or fm.get("claim_epoch")),
        }
        for s in card_sids:
            _add_sid(s, uid, actor=card_agent)

        card_windows: list[dict[str, Any]] = []
        cur_start: float | None = None
        cur_start_min = False
        cur_agent = card_agent

        for h in history:
            txt = str(h.get("text") or "")
            low = txt.lower()
            h_ts, is_min = _parse_history_ts_with_precision(str(h.get("ts") or ""))
            if h_ts is None:
                continue

            m_ag = _HIST_AGENT_ASSIGNED_RE.search(txt)
            parsed_agent = ""
            if m_ag:
                parsed_agent = (m_ag.group(2) or m_ag.group(1) or "").strip()

            is_start = bool(
                re.search(r"(?:→|->)\s*in_progress\b", low)
                or "assigned" in low
                or "replaced by" in low
                or re.search(r"\bclaimed\b", low)
            )
            is_end = bool(
                re.search(r"status\s+in_progress\s*(?:→|->)\s*(?:done|todo|blocked|deferred|moved)\b", low)
                or re.search(r"(?:→|->)\s*(?:done|todo|blocked|deferred|moved)\b", low)
                or "cleared agent" in low
                or "reclaimed" in low
                or "rewound" in low
            )

            if is_start and not is_end:
                if cur_start is not None:
                    end_prev = h_ts + 59.999 if is_min else h_ts
                    card_windows.append({
                        "card_uid": uid,
                        "start_ts": cur_start,
                        "end_ts": max(cur_start, end_prev),
                        "session_id": "",
                        "agent": cur_agent or card_agent,
                        "tool": card_tool,
                        "_start_min": cur_start_min,
                        "_end_min": is_min,
                    })
                cur_start = h_ts
                cur_start_min = is_min
                if parsed_agent:
                    cur_agent = parsed_agent
            elif is_end:
                end_ts = h_ts + 59.999 if is_min else h_ts
                if cur_start is None:
                    m_st = _HIST_STARTED_RE.search(txt)
                    if m_st:
                        st_ep, st_min = _parse_started_with_et_fallback(m_st.group(1))
                        if st_ep is not None:
                            cur_start = st_ep
                            cur_start_min = st_min
                if cur_start is not None:
                    card_windows.append({
                        "card_uid": uid,
                        "start_ts": cur_start,
                        "end_ts": max(cur_start, end_ts),
                        "session_id": "",
                        "agent": cur_agent or card_agent,
                        "tool": card_tool,
                        "_start_min": cur_start_min,
                        "_end_min": is_min,
                    })
                    cur_start = None
                    cur_start_min = False

        fm_claimed_ep = _parse_iso_epoch(fm.get("claimed_at")) or _parse_iso_epoch(fm.get("started_at"))
        fm_started_ep, fm_started_min = _parse_started_with_et_fallback(str(fm.get("started") or ""))
        fm_end_ep = (
            _parse_iso_epoch(fm.get("completed_at"))
            or _parse_iso_epoch(fm.get("completed"))
            or _parse_iso_epoch(fm.get("done_at"))
        )
        eff_fm_start = fm_claimed_ep if fm_claimed_ep is not None else fm_started_ep
        eff_fm_min = False if fm_claimed_ep is not None else fm_started_min

        status = str(card.get("status") or "").strip().lower()
        if status == "in_progress":
            active_start = eff_fm_start if eff_fm_start is not None else cur_start
            active_min = eff_fm_min if eff_fm_start is not None else cur_start_min
            if active_start is not None:
                card_windows.append({
                    "card_uid": uid,
                    "start_ts": active_start,
                    "end_ts": None,
                    "session_id": primary_sid,
                    "agent": cur_agent or card_agent,
                    "tool": card_tool,
                    "_start_min": active_min,
                    "_end_min": False,
                })
                cur_start = None
        else:
            if cur_start is not None and fm_end_ep is not None:
                card_windows.append({
                    "card_uid": uid,
                    "start_ts": cur_start,
                    "end_ts": max(cur_start, fm_end_ep),
                    "session_id": primary_sid,
                    "agent": cur_agent or card_agent,
                    "tool": card_tool,
                    "_start_min": cur_start_min,
                    "_end_min": False,
                })
                cur_start = None
            elif eff_fm_start is not None and fm_end_ep is not None and not card_windows:
                card_windows.append({
                    "card_uid": uid,
                    "start_ts": eff_fm_start,
                    "end_ts": max(eff_fm_start, fm_end_ep),
                    "session_id": primary_sid,
                    "agent": card_agent,
                    "tool": card_tool,
                    "_start_min": eff_fm_min,
                    "_end_min": False,
                })

        # Enrich/supplement windows with ledger claim/done events for this card
        ev_list = sorted(
            ledger_by_uid.get(uid) or [],
            key=lambda e: float(e.get("ts_epoch") or _parse_iso_epoch(e.get("ts")) or 0.0),
        )
        pending_claim_ev: dict[str, Any] | None = None
        for ev in ev_list:
            ev_ts = ev.get("ts_epoch")
            if isinstance(ev_ts, bool) or not isinstance(ev_ts, (int, float)) or not math.isfinite(float(ev_ts)):
                ev_ts = _parse_iso_epoch(ev.get("ts"))
            if ev_ts is None or float(ev_ts) <= 0.0:
                continue
            ev_ep = float(ev_ts)
            ev_kind = str(ev.get("kind") or "").strip().lower()
            ev_out = str(ev.get("attempt_outcome") or "").strip().lower()
            ev_sid = str(ev.get("session_id") or "").strip()
            ev_act = str(ev.get("actor") or "").strip()
            ev_tl = str(ev.get("tool") or "").strip().lower()

            if ev_kind == "claim":
                matched_w = None
                for w in card_windows:
                    if abs(w["start_ts"] - ev_ep) <= 120.0:
                        matched_w = w
                        break
                if matched_w is not None:
                    if matched_w["_start_min"]:
                        matched_w["start_ts"] = ev_ep
                        matched_w["_start_min"] = False
                    if ev_sid and not matched_w["session_id"]:
                        matched_w["session_id"] = ev_sid
                    if ev_act and not matched_w["agent"]:
                        matched_w["agent"] = ev_act
                    if ev_tl:
                        matched_w["claim_tool"] = ev_tl
                        matched_w["tool"] = ev_tl
                else:
                    pending_claim_ev = {"ts": ev_ep, "sid": ev_sid, "actor": ev_act, "tool": ev_tl}
            elif ev_out in ("verified_done", *REWORK_ATTEMPT_OUTCOMES):
                matched_end = False
                for w in card_windows:
                    if w["end_ts"] is not None and abs(w["end_ts"] - ev_ep) <= 120.0:
                        if w["_end_min"]:
                            w["end_ts"] = max(w["start_ts"], ev_ep)
                            w["_end_min"] = False
                        if ev_sid and not w["session_id"]:
                            w["session_id"] = ev_sid
                        if ev_act and not w["agent"]:
                            w["agent"] = ev_act
                        matched_end = True
                        break
                if not matched_end and cur_start is not None and ev_ep >= cur_start:
                    card_windows.append({
                        "card_uid": uid,
                        "start_ts": cur_start,
                        "end_ts": ev_ep,
                        "session_id": ev_sid or primary_sid,
                        "agent": ev_act or cur_agent or card_agent,
                        "tool": ev_tl or card_tool,
                        "claim_tool": ev_tl,
                        "_start_min": cur_start_min,
                        "_end_min": False,
                    })
                    cur_start = None
                    pending_claim_ev = None
                elif not matched_end and pending_claim_ev is not None and ev_ep >= pending_claim_ev["ts"]:
                    card_windows.append({
                        "card_uid": uid,
                        "start_ts": pending_claim_ev["ts"],
                        "end_ts": ev_ep,
                        "session_id": pending_claim_ev["sid"] or ev_sid or primary_sid,
                        "agent": pending_claim_ev["actor"] or ev_act or card_agent,
                        "tool": pending_claim_ev["tool"] or ev_tl or card_tool,
                        "claim_tool": pending_claim_ev["tool"] or ev_tl,
                        "_start_min": False,
                        "_end_min": False,
                    })
                    pending_claim_ev = None

        if pending_claim_ev is not None and status == "in_progress":
            if not any(w["end_ts"] is None for w in card_windows):
                card_windows.append({
                    "card_uid": uid,
                    "start_ts": pending_claim_ev["ts"],
                    "end_ts": None,
                    "session_id": pending_claim_ev["sid"] or primary_sid,
                    "agent": pending_claim_ev["actor"] or card_agent,
                    "tool": pending_claim_ev["tool"] or card_tool,
                    "claim_tool": pending_claim_ev["tool"],
                    "_start_min": False,
                    "_end_min": False,
                })

        if primary_sid:
            for w in card_windows:
                if not w["session_id"]:
                    w["session_id"] = primary_sid

        windows.extend(card_windows)

    for prow in presence_rows:
        if not isinstance(prow, dict):
            continue
        p_sid = str(prow.get("session_id") or "").strip()
        p_card = str(prow.get("card") or prow.get("last_card") or "").strip()
        p_epic = str(prow.get("epic") or "").strip()
        p_agent = str(prow.get("agent") or "").strip()
        if not (p_sid and p_card):
            continue
        resolved_uid = ""
        if "/" in p_card:
            resolved_uid = alias_to_uid.get(p_card, p_card if p_card in cards_by_uid else "")
        elif p_epic:
            cand = f"{p_epic}/{p_card}"
            resolved_uid = alias_to_uid.get(cand, cand if cand in cards_by_uid else "")
        else:
            resolved_uid = alias_to_uid.get(p_card, "")
        if resolved_uid:
            _add_sid(p_sid, resolved_uid, actor=p_agent)
            if resolved_uid in uid_meta and p_agent and not uid_meta[resolved_uid].get("actor"):
                uid_meta[resolved_uid]["actor"] = p_agent

    claim_window_tuples: list[tuple[str, float, float | None, str, str]] = [
        (w["card_uid"], float(w["start_ts"]), float(w["end_ts"]) if w["end_ts"] is not None else None, w["session_id"], w["agent"])
        for w in windows
    ]

    return {
        "sid_to_uids": dict(sid_to_uids),
        "hashed_sid_to_uids": dict(hashed_sid_to_uids),
        "sid_to_actors": dict(sid_to_actors),
        "uid_meta": uid_meta,
        "alias_to_uid": alias_to_uid,
        "windows": windows,
        "claim_windows": claim_window_tuples,
    }


def _session_ids_compatible(win_sid: str, ev_sid: str) -> bool:
    """True unless both session IDs are non-empty and identify different sessions."""
    if not win_sid or not ev_sid:
        return True
    if win_sid == ev_sid:
        return True
    if _hash_session_id_short(win_sid) == ev_sid or _hash_session_id_short(ev_sid) == win_sid:
        return True
    return False


def attribute_event_to_card(
    event: dict[str, Any],
    attr_index: dict[str, Any],
    *,
    now_epoch: float | None = None,
) -> tuple[str, str, str, int, dict[str, Any] | None]:
    """Attribute an event with no explicit ``card_uid`` to a single unambiguous card.

    1. First match by ``session_id`` (raw or 16-hex hashed). If ``>1`` cards share the
       same ``session_id``, allow a strictly unambiguous claim window among ONLY those
       session-matched cards to disambiguate sequential cards in one conversation;
       otherwise fail closed (``card_uid=""``) with an ``ambiguous_session_attribution`` warning.
    2. Second, if ``session_id`` had zero card matches, fall back to active/completed
       claim windows ``[start_ts, end_ts or now]``. Attributes ONLY when strictly ``1``
       card matches (or matching ``tool``/``actor`` narrows overlapping concurrent cards
       unambiguously to ``1``). Never guesses across ambiguous concurrent cards.
    """
    alias_to_uid: dict[str, str] = attr_index.get("alias_to_uid") or {}
    uid_meta: dict[str, dict[str, Any]] = attr_index.get("uid_meta") or {}
    sid_to_uids: dict[str, set[str]] = attr_index.get("sid_to_uids") or {}
    hashed_sid_to_uids: dict[str, set[str]] = attr_index.get("hashed_sid_to_uids") or {}
    sid_to_actors: dict[str, set[str]] = attr_index.get("sid_to_actors") or {}
    windows: list[dict[str, Any]] = attr_index.get("windows") or []

    explicit_uid = str(event.get("card_uid") or "").strip()
    if explicit_uid:
        canon = alias_to_uid.get(explicit_uid, explicit_uid)
        meta = uid_meta.get(canon) or {}
        st = str(event.get("stage") or meta.get("stage") or _infer_stage_from_card_id(canon)).strip().upper()
        act = str(event.get("actor") or meta.get("actor") or "").strip()
        ep = _nonneg_int(event.get("claim_epoch") or meta.get("claim_epoch"))
        return canon, st, act, ep, None

    ev_sid = str(event.get("_raw_session_id") or event.get("session_id") or "").strip()
    ev_tool = str(event.get("tool") or "").strip().lower()
    ev_actor = str(event.get("actor") or "").strip()
    raw_ts = event.get("ts_epoch")
    ev_ts: float | None = None
    if not isinstance(raw_ts, bool) and isinstance(raw_ts, (int, float)) and math.isfinite(float(raw_ts)) and float(raw_ts) > 0.0:
        ev_ts = float(raw_ts)
    else:
        parsed_ts = _parse_iso_epoch(event.get("timestamp") or event.get("ts"))
        if parsed_ts is not None and parsed_ts > 0.0:
            ev_ts = float(parsed_ts)
    ref_now = float(now_epoch) if now_epoch is not None else time.time()

    def _window_matches(w: dict[str, Any], ts_val: float) -> bool:
        if ts_val < float(w["start_ts"]):
            return False
        end_ts = w.get("end_ts")
        if end_ts is None:
            return ts_val <= (ref_now + 5.0)
        return ts_val <= float(end_ts)

    def _return_uid(uid: str, fallback_actor: str = "") -> tuple[str, str, str, int, None]:
        meta = uid_meta.get(uid) or {}
        stage = str(meta.get("stage") or _infer_stage_from_card_id(uid))
        eff_actor = fallback_actor or str(meta.get("actor") or "")
        claim_epoch = _nonneg_int(meta.get("claim_epoch"))
        return uid, stage, eff_actor, claim_epoch, None

    actors = sorted(sid_to_actors.get(ev_sid) or set()) if ev_sid else []
    sid_actor = actors[0] if len(actors) == 1 else ""

    if ev_sid:
        matched_set = set(sid_to_uids.get(ev_sid) or set())
        if not matched_set:
            matched_set = set(hashed_sid_to_uids.get(ev_sid) or set())
        matched_uids = sorted(matched_set)
        if len(matched_uids) == 1:
            return _return_uid(matched_uids[0], ev_actor or sid_actor)
        if len(matched_uids) > 1:
            if ev_ts is not None and windows:
                win_uids = sorted({
                    w["card_uid"]
                    for w in windows
                    if w["card_uid"] in matched_set and _window_matches(w, ev_ts)
                })
                if len(win_uids) == 1:
                    return _return_uid(win_uids[0], ev_actor or sid_actor)
            warn = {
                "tool": "attribution",
                "code": "ambiguous_session_attribution",
                "message": (
                    f"Session {ev_sid!r} matched {len(matched_uids)} cards ({', '.join(matched_uids)}); "
                    "bucketed as unattributed (card_uid='') without guessing."
                ),
                "path": "",
                "line": None,
            }
            return "", "", ev_actor or sid_actor, 0, warn

    # Step 2: Clean unambiguous time-window fallback
    if ev_ts is not None and windows:
        cand_windows = [
            w for w in windows
            if _window_matches(w, ev_ts) and _session_ids_compatible(str(w.get("session_id") or ""), ev_sid)
        ]
        cand_uids = sorted({w["card_uid"] for w in cand_windows})
        if len(cand_uids) == 1:
            return _return_uid(cand_uids[0], ev_actor or sid_actor)
        if len(cand_uids) > 1:
            # Narrow only when every overlapping candidate declares an explicit claim_tool/agent and strictly 1 matches
            if ev_tool:
                tools_by_uid: dict[str, set[str]] = collections.defaultdict(set)
                for w in cand_windows:
                    u = w["card_uid"]
                    t = str(w.get("claim_tool") or "").strip().lower()
                    if t:
                        tools_by_uid[u].add(t)
                if all(bool(tools_by_uid.get(u)) for u in cand_uids):
                    tool_hits = [u for u in cand_uids if ev_tool in tools_by_uid[u]]
                    if len(tool_hits) == 1:
                        return _return_uid(tool_hits[0], ev_actor or sid_actor)
            if ev_actor:
                agents_by_uid: dict[str, set[str]] = collections.defaultdict(set)
                for w in cand_windows:
                    u = w["card_uid"]
                    a = str(w.get("agent") or (uid_meta.get(u) or {}).get("actor") or "").strip()
                    if a:
                        agents_by_uid[u].add(a)
                if all(bool(agents_by_uid.get(u)) for u in cand_uids):
                    agent_hits = [u for u in cand_uids if ev_actor in agents_by_uid[u]]
                    if len(agent_hits) == 1:
                        return _return_uid(agent_hits[0], ev_actor or sid_actor)

    return "", "", ev_actor or sid_actor, 0, None


def compute_finops_leaderboard(
    repo_root: Path | str,
    epic_filter: str | None = None,
    card_filter: str | None = None,
    include_private: bool = True,
) -> dict[str, Any]:
    """Compute empirical multi-agent FinOps leaderboard combining rollup, ledger, and card state."""
    root = Path(repo_root).expanduser().resolve()
    pricing_table = load_pricing_table(root)
    pricing_status = check_pricing_staleness(pricing_table)
    pricing_warnings = list(pricing_status["warnings"])

    card_index = _collect_repo_cards(root)
    cards_by_uid: dict[str, dict[str, Any]] = card_index["cards_by_uid"]
    alias_to_uid: dict[str, str] = card_index["alias_to_uid"]
    private_epics: set[str] = card_index["private_epics"]
    policy: dict[str, Any] = card_index["policy"]

    records, archived_count, live_count = _combine_rollup_and_ledger_records(root)
    attr_index = build_card_claim_window_index(
        root,
        card_index=card_index,
        ledger_events=records,
    )

    # Pre-scan rework claim_epochs and session_ids per resolved card so prior active
    # events in the same failed attempt epoch/session are attributed as rework.
    rework_epochs_by_card: dict[str, set[int]] = collections.defaultdict(set)
    rework_sessions_by_card: dict[str, set[str]] = collections.defaultdict(set)
    cards_with_rework: set[str] = set()

    resolved_records: list[dict[str, Any]] = []
    for rec in records:
        raw_uid = rec["card_uid"]
        eff_stage = rec["stage"]
        eff_actor = rec["actor"]
        eff_claim_epoch = rec["claim_epoch"]
        if not raw_uid:
            attr_uid, attr_stage, attr_actor, attr_ep, _attr_warn = attribute_event_to_card(
                rec,
                attr_index,
            )
            if attr_uid:
                raw_uid = attr_uid
                if not eff_stage:
                    eff_stage = attr_stage
                if not eff_actor:
                    eff_actor = attr_actor
                if eff_claim_epoch <= 0 and attr_ep > 0:
                    eff_claim_epoch = attr_ep
        canonical_uid = alias_to_uid.get(raw_uid, "")
        card = cards_by_uid.get(canonical_uid) if canonical_uid else None
        card_key = canonical_uid or raw_uid
        if not _matches_filters(raw_uid, card, epic_filter=epic_filter, card_filter=card_filter):
            continue
        outcome = rec["attempt_outcome"]
        if outcome in REWORK_ATTEMPT_OUTCOMES:
            if card_key:
                cards_with_rework.add(card_key)
                if eff_claim_epoch > 0:
                    rework_epochs_by_card[card_key].add(eff_claim_epoch)
                if rec["session_id"]:
                    rework_sessions_by_card[card_key].add(rec["session_id"])
        resolved_records.append({
            **rec,
            "card_uid": raw_uid,
            "stage": eff_stage,
            "actor": eff_actor,
            "claim_epoch": eff_claim_epoch,
            "_card": card,
            "_card_key": card_key,
        })

    groups: dict[tuple[str, str, str], dict[str, Any]] = {}
    stages: dict[str, dict[str, Any]] = {}
    card_nonrework_events: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    card_rework_groups: dict[str, set[tuple[str, str, str]]] = collections.defaultdict(set)
    card_wall_sum: dict[str, float] = collections.defaultdict(float)
    redacted_private_events = 0
    redacted_private_cards: set[str] = set()

    def _get_group(gk: tuple[str, str, str]) -> dict[str, Any]:
        slot = groups.get(gk)
        if slot is None:
            slot = {
                "tool": gk[0],
                "model": gk[1],
                "model_family": gk[2],
                "verified_cards": 0,
                "verified_cost_usd": 0.0,
                "rework_cost_usd": 0.0,
                "unattributed_cost_usd": 0.0,
                "estimated_cost_usd": 0.0,
                "total_tokens": 0,
                "cache_read_tokens": 0,
                "cache_write_tokens": 0,
                "cache_denom_tokens": 0,
                "total_acus": 0.0,
                "claim_count": 0,
                "retry_loop_stalls": 0,
                "cards_touched": set(),
                "verified_card_uids": set(),
                "verify_attempted_cards": set(),
                "first_pass_cards": set(),
                "cycle_times": [],
                "cost_source_counts": collections.Counter(),
                "metered_source_counts": collections.Counter(),
                "metered_events": 0,
                "unmetered_events": 0,
                "unpriced_events": 0,
                "unpriced_tokens": 0,
                "prefix_fallback_events": 0,
                "unpriced_models": set(),
                "prefix_fallback_models": set(),
                "metered_cards": set(),
                "explicit_usd": 0.0,
                "estimated_usd": 0.0,
            }
            groups[gk] = slot
        return slot

    def _get_stage(st: str) -> dict[str, Any]:
        key = st or "unknown"
        slot = stages.get(key)
        if slot is None:
            slot = {
                "stage": key,
                "verified_cards": 0,
                "verified_cost_usd": 0.0,
                "rework_cost_usd": 0.0,
                "unattributed_cost_usd": 0.0,
                "total_tokens": 0,
                "metered_events": 0,
                "unmetered_events": 0,
                "unpriced_events": 0,
                "unpriced_tokens": 0,
                "verify_attempted_cards": set(),
                "first_pass_cards": set(),
                "cycle_times": [],
            }
            stages[key] = slot
        return slot

    summary_verified_cost = 0.0
    summary_rework_cost = 0.0
    summary_unattributed_cost = 0.0
    summary_estimated_cost = 0.0
    summary_total_tokens = 0
    summary_cache_read = 0
    summary_cache_write = 0
    summary_cache_denom = 0
    summary_total_acus = 0.0
    summary_claims = 0
    summary_stalls = 0
    summary_cards_touched: set[str] = set()
    summary_metered_cards: set[str] = set()
    summary_metered_events = 0
    summary_unmetered_events = 0
    summary_unpriced_events = 0
    summary_unpriced_tokens = 0
    summary_prefix_fallback_events = 0
    summary_unpriced_models: set[str] = set()
    summary_prefix_fallback_models: set[str] = set()

    for rec in resolved_records:
        card = rec["_card"]
        card_key = rec["_card_key"]
        raw_uid = rec["card_uid"]
        is_private_card = _infer_event_is_private(raw_uid, card, private_epics, policy)
        outcome = rec["attempt_outcome"]
        is_rework_attempt = bool(
            outcome in REWORK_ATTEMPT_OUTCOMES
            or (card_key and rec["claim_epoch"] > 0 and rec["claim_epoch"] in rework_epochs_by_card[card_key])
            or (card_key and rec["session_id"] and rec["session_id"] in rework_sessions_by_card[card_key])
        )
        cs = rec["cost_source"] if rec["cost_source"] in VALID_COST_SOURCES else "unattributed"
        cost_source_known = cs in ("explicit", "user_pricing_table")
        card_verified_done = bool(card["card_verified_done"]) if card is not None else False

        gate = evaluate_finops_attribution_gate(
            has_card_uid=bool(raw_uid),
            card_verified_done=card_verified_done,
            is_rework_attempt=is_rework_attempt,
            cost_source_known=cost_source_known,
            is_private_card=is_private_card,
            is_public_share=not include_private,
        )
        if gate == "redact_private_from_share":
            redacted_private_events += rec["event_count"]
            if card_key:
                redacted_private_cards.add(card_key)
            continue

        gk = _resolve_event_group(rec, card)
        st_name = _resolve_event_stage(rec, card, raw_uid)
        grp = _get_group(gk)
        stg = _get_stage(st_name)

        ev_tok = rec["tokens"]
        ev_cr = _nonneg_int(rec.get("cache_read_tokens"))
        ev_cw = _nonneg_int(rec.get("cache_write_tokens"))
        if rec.get("cache_denom_tokens") is not None:
            ev_denom = _nonneg_int(rec.get("cache_denom_tokens"))
        else:
            ev_denom = compute_cache_hit_metrics(
                gk[0],
                _nonneg_int(rec.get("input_tokens")),
                ev_cr,
                ev_cw,
            )["cache_denom_tokens"]
        ev_cost = _nonneg_float(rec.get("cost_usd"))
        ev_wall = rec["wall_seconds"]
        ev_acus = _nonneg_float(rec.get("acus"))
        grp["total_tokens"] += ev_tok
        grp["cache_read_tokens"] += ev_cr
        grp["cache_write_tokens"] += ev_cw
        grp["cache_denom_tokens"] += ev_denom
        grp["total_acus"] += ev_acus
        stg["total_tokens"] += ev_tok
        summary_total_tokens += ev_tok
        summary_cache_read += ev_cr
        summary_cache_write += ev_cw
        summary_cache_denom += ev_denom
        summary_total_acus += ev_acus

        grp["claim_count"] += rec["claim_count"]
        summary_claims += rec["claim_count"]
        if rec["kind"] in ("retry_loop", "retry_loop_stall"):
            grp["retry_loop_stalls"] += rec["event_count"]
            summary_stalls += rec["event_count"]

        grp["cost_source_counts"][cs] += rec["event_count"]
        ev_is_unpriced = _event_is_unpriced(rec)
        model_label = str(rec.get("model") or "").strip() or gk[1]
        if _event_has_cost_telemetry(rec):
            grp["metered_events"] += rec["event_count"]
            grp["metered_source_counts"][cs] += rec["event_count"]
            stg["metered_events"] += rec["event_count"]
            summary_metered_events += rec["event_count"]
            if card_key:
                grp["metered_cards"].add(card_key)
                summary_metered_cards.add(card_key)
        else:
            grp["unmetered_events"] += rec["event_count"]
            stg["unmetered_events"] += rec["event_count"]
            summary_unmetered_events += rec["event_count"]
            if ev_is_unpriced and ev_tok > 0:
                up_ev = _nonneg_int(rec.get("unpriced_events")) or rec["event_count"]
                up_tok = _nonneg_int(rec.get("unpriced_tokens")) or ev_tok
                grp["unpriced_events"] += up_ev
                grp["unpriced_tokens"] += up_tok
                stg["unpriced_events"] += up_ev
                stg["unpriced_tokens"] += up_tok
                summary_unpriced_events += up_ev
                summary_unpriced_tokens += up_tok
                if model_label and model_label != "unknown":
                    grp["unpriced_models"].add(model_label)
                    summary_unpriced_models.add(model_label)
        if cs == "prefix_fallback":
            grp["prefix_fallback_events"] += rec["event_count"]
            summary_prefix_fallback_events += rec["event_count"]
            if model_label and model_label != "unknown":
                grp["prefix_fallback_models"].add(model_label)
                summary_prefix_fallback_models.add(model_label)
        if cost_source_known:
            grp["explicit_usd"] += ev_cost
        else:
            grp["estimated_usd"] += ev_cost

        if card_key:
            grp["cards_touched"].add(card_key)
            summary_cards_touched.add(card_key)

        if gate == "attribute_rework":
            grp["rework_cost_usd"] += ev_cost
            stg["rework_cost_usd"] += ev_cost
            summary_rework_cost += ev_cost
            if card_key:
                card_rework_groups[card_key].add(gk)
                grp["verify_attempted_cards"].add(card_key)
                stg["verify_attempted_cards"].add(card_key)
        elif gate == "attribute_verified_explicit":
            grp["verified_cost_usd"] += ev_cost
            stg["verified_cost_usd"] += ev_cost
            summary_verified_cost += ev_cost
        elif gate == "attribute_verified_estimated":
            grp["verified_cost_usd"] += ev_cost
            grp["estimated_cost_usd"] += ev_cost
            stg["verified_cost_usd"] += ev_cost
            summary_verified_cost += ev_cost
            summary_estimated_cost += ev_cost
        else:
            grp["unattributed_cost_usd"] += ev_cost
            stg["unattributed_cost_usd"] += ev_cost
            summary_unattributed_cost += ev_cost
            if cs in ("estimated_fallback", "prefix_fallback"):
                grp["estimated_cost_usd"] += ev_cost
                summary_estimated_cost += ev_cost

        if not is_rework_attempt and card_key:
            card_nonrework_events[card_key].append({**rec, "_group": gk, "_stage": st_name, "_card": card})
            card_wall_sum[card_key] += ev_wall

    summary_cycle_times: list[float] = []
    summary_verify_attempted: set[str] = set()
    summary_first_pass: set[str] = set()

    for card_key, ev_list in card_nonrework_events.items():
        card = ev_list[0]["_card"]
        if card is None or not card["card_verified_done"]:
            continue

        # Attribute verified card completion to explicit verified_done marker, else matching writer, else latest non-rework event
        done_markers = [e for e in ev_list if e["attempt_outcome"] == "verified_done"]
        if done_markers:
            winner = max(done_markers, key=lambda e: e["ts_epoch"])
        else:
            writer_matches = [
                e for e in ev_list
                if card["writer_model"] and e["model"] == card["writer_model"]
            ]
            pool = writer_matches or ev_list
            winner = max(pool, key=lambda e: e["ts_epoch"])

        win_gk = winner["_group"]
        win_stage = winner["_stage"] or card["stage"] or "unknown"
        grp = _get_group(win_gk)
        stg = _get_stage(win_stage)

        if card_key not in grp["verified_card_uids"]:
            grp["verified_card_uids"].add(card_key)
            grp["verified_cards"] += 1
            stg["verified_cards"] += 1

        grp["verify_attempted_cards"].add(card_key)
        stg["verify_attempted_cards"].add(card_key)
        summary_verify_attempted.add(card_key)

        is_first_pass = (card_key not in cards_with_rework) and (not card["history_has_rework"])
        if is_first_pass:
            grp["first_pass_cards"].add(card_key)
            stg["first_pass_cards"].add(card_key)
            summary_first_pass.add(card_key)

        cycle_sec = card["cycle_seconds"]
        if cycle_sec is None or cycle_sec <= 0.0:
            w_sum = card_wall_sum.get(card_key, 0.0)
            cycle_sec = round(w_sum, 3) if w_sum > 0.0 else None
        if cycle_sec is not None and cycle_sec > 0.0:
            grp["cycle_times"].append(cycle_sec)
            stg["cycle_times"].append(cycle_sec)
            summary_cycle_times.append(cycle_sec)

        if card["history_retry_stalls"] > 0:
            grp["retry_loop_stalls"] += card["history_retry_stalls"]
            summary_stalls += card["history_retry_stalls"]

    for card_key, r_groups in card_rework_groups.items():
        summary_verify_attempted.add(card_key)
        for rgk in r_groups:
            if rgk in groups:
                groups[rgk]["verify_attempted_cards"].add(card_key)

    rows: list[dict[str, Any]] = []
    for grp in groups.values():
        v_cards = grp["verified_cards"]
        v_cost = round(grp["verified_cost_usd"], 6)
        r_cost = round(grp["rework_cost_usd"], 6)
        u_cost = round(grp["unattributed_cost_usd"], 6)

        v_att = len(grp["verify_attempted_cards"])
        fp_rate = round(len(grp["first_pass_cards"]) / v_att, 4) if v_att > 0 else None

        claim_denom = grp["claim_count"] if grp["claim_count"] > 0 else len(grp["cards_touched"])
        retry_rate = round(min(1.0, grp["retry_loop_stalls"] / claim_denom), 4) if claim_denom > 0 else 0.0

        med_cycle = round(float(statistics.median(grp["cycle_times"])), 3) if grp["cycle_times"] else None

        counts = dict(grp["cost_source_counts"])
        metered_counts = dict(grp["metered_source_counts"])
        row_has_telemetry = grp["metered_events"] > 0
        cost_per_card = round(v_cost / v_cards, 6) if (v_cards > 0 and row_has_telemetry) else None
        if counts and not row_has_telemetry:
            primary_source = "unmetered"
        else:
            primary_counts = metered_counts or counts
            if len(primary_counts) == 1:
                primary_source = next(iter(primary_counts.keys()))
            elif primary_counts:
                primary_source = "mixed"
            else:
                primary_source = "unattributed"
        sample_warning = (
            f"Low sample size (n={v_cards} verified cards; recommend n>={DEFAULT_MIN_SAMPLE_CARDS})"
            if v_cards < DEFAULT_MIN_SAMPLE_CARDS
            else ""
        )

        row_cr = _nonneg_int(grp["cache_read_tokens"])
        row_cw = _nonneg_int(grp["cache_write_tokens"])
        row_denom = _nonneg_int(grp["cache_denom_tokens"])
        if row_denom > 0:
            row_ratio = max(0.0, min(1.0, min(row_cr, row_denom) / float(row_denom)))
            row_hit_ratio: float | None = round(row_ratio, 4)
            row_hit_pct: float | None = round(row_ratio * 100.0, 1)
        else:
            row_hit_ratio = None
            row_hit_pct = None

        rows.append({
            "tool": grp["tool"],
            "model": grp["model"],
            "model_family": grp["model_family"],
            "verified_cards": v_cards,
            "cost_per_verified_card_usd": cost_per_card,
            "verified_cost_usd": v_cost if row_has_telemetry else None,
            "rework_cost_usd": r_cost if row_has_telemetry else None,
            "unattributed_cost_usd": u_cost if row_has_telemetry else None,
            "estimated_cost_usd": round(grp["estimated_cost_usd"], 6) if row_has_telemetry else None,
            "total_tokens": grp["total_tokens"],
            "cache_read_tokens": row_cr,
            "cache_write_tokens": row_cw,
            "cache_denom_tokens": row_denom,
            "cache_hit_ratio": row_hit_ratio,
            "cache_hit_pct": row_hit_pct,
            "total_acus": round(grp["total_acus"], 6),
            "first_pass_verify_rate": fp_rate,
            "retry_loop_rate": retry_rate,
            "median_cycle_seconds": med_cycle,
            "has_cost_telemetry": row_has_telemetry,
            "unmetered_cards": len(grp["cards_touched"] - grp["metered_cards"]),
            "unmetered_events": grp["unmetered_events"],
            "unpriced_events": grp["unpriced_events"],
            "unpriced_tokens": grp["unpriced_tokens"],
            "prefix_fallback_events": grp["prefix_fallback_events"],
            "cost_source_summary": {
                "primary": primary_source,
                "counts": counts,
                "explicit_usd": round(grp["explicit_usd"], 6),
                "estimated_usd": round(grp["estimated_usd"], 6),
            },
            "sample_size_warning": sample_warning,
        })

    rows.sort(
        key=lambda r: (
            0 if r["verified_cards"] > 0 else 1,
            r["cost_per_verified_card_usd"] if r["cost_per_verified_card_usd"] is not None else float("inf"),
            -r["verified_cards"],
            r["tool"],
            r["model"],
        )
    )

    by_stage: list[dict[str, Any]] = []
    for st_key in sorted(stages.keys()):
        st = stages[st_key]
        v_att = len(st["verify_attempted_cards"])
        st_has_tel = st["metered_events"] > 0
        st_hide_zero = (not st_has_tel) and (st["verified_cards"] > 0 or st["unmetered_events"] > 0)
        by_stage.append({
            "stage": st["stage"],
            "verified_cards": st["verified_cards"],
            "verified_cost_usd": None if st_hide_zero else round(st["verified_cost_usd"], 6),
            "rework_cost_usd": None if st_hide_zero else round(st["rework_cost_usd"], 6),
            "unattributed_cost_usd": None if st_hide_zero else round(st["unattributed_cost_usd"], 6),
            "total_tokens": st["total_tokens"],
            "has_cost_telemetry": st_has_tel,
            "unpriced_events": st["unpriced_events"],
            "unpriced_tokens": st["unpriced_tokens"],
            "first_pass_verify_rate": round(len(st["first_pass_cards"]) / v_att, 4) if v_att > 0 else None,
            "median_cycle_seconds": round(float(statistics.median(st["cycle_times"])), 3)
            if st["cycle_times"]
            else None,
        })

    total_verified_cards = sum(r["verified_cards"] for r in rows)
    sum_att = len(summary_verify_attempted)
    sum_claim_denom = summary_claims if summary_claims > 0 else len(summary_cards_touched)
    summary_has_telemetry = summary_metered_events > 0
    summary_hide_zero = (not summary_has_telemetry) and (
        total_verified_cards > 0 or summary_unmetered_events > 0 or summary_unpriced_events > 0
    )
    if summary_unpriced_models:
        pricing_warnings.append(
            f"Unpriced model(s) with no matching pricing rate ({summary_unpriced_events} event(s), "
            f"{summary_unpriced_tokens} tokens): {', '.join(sorted(summary_unpriced_models))}."
        )
    if summary_prefix_fallback_models:
        pricing_warnings.append(
            f"Prefix-fallback pricing applied for snapshot model(s) ({summary_prefix_fallback_events} event(s)): "
            f"{', '.join(sorted(summary_prefix_fallback_models))}."
        )
    if summary_cache_denom > 0:
        sum_ratio = max(0.0, min(1.0, min(summary_cache_read, summary_cache_denom) / float(summary_cache_denom)))
        summary_hit_ratio: float | None = round(sum_ratio, 4)
        summary_hit_pct: float | None = round(sum_ratio * 100.0, 1)
    else:
        summary_hit_ratio = None
        summary_hit_pct = None

    summary = {
        "total_verified_cards": total_verified_cards,
        "verified_cost_usd": None if summary_hide_zero else round(summary_verified_cost, 6),
        "rework_cost_usd": None if summary_hide_zero else round(summary_rework_cost, 6),
        "unattributed_cost_usd": None if summary_hide_zero else round(summary_unattributed_cost, 6),
        "estimated_cost_usd": None if summary_hide_zero else round(summary_estimated_cost, 6),
        "total_cost_usd": None
        if summary_hide_zero
        else round(summary_verified_cost + summary_rework_cost + summary_unattributed_cost, 6),
        "total_tokens": summary_total_tokens,
        "cache_read_tokens": summary_cache_read,
        "cache_write_tokens": summary_cache_write,
        "cache_denom_tokens": summary_cache_denom,
        "cache_hit_ratio": summary_hit_ratio,
        "cache_hit_pct": summary_hit_pct,
        "total_acus": round(summary_total_acus, 6),
        "first_pass_verify_rate": round(len(summary_first_pass) / sum_att, 4) if sum_att > 0 else None,
        "retry_loop_rate": round(min(1.0, summary_stalls / sum_claim_denom), 4) if sum_claim_denom > 0 else 0.0,
        "median_cycle_seconds": round(float(statistics.median(summary_cycle_times)), 3)
        if summary_cycle_times
        else None,
        "redacted_private_cards": len(redacted_private_cards),
        "redacted_private_events": redacted_private_events,
        "archived_events_count": archived_count,
        "live_events_count": live_count,
        "has_cost_telemetry": summary_has_telemetry,
        "unmetered_cards": len(summary_cards_touched - summary_metered_cards),
        "unmetered_events": summary_unmetered_events,
        "unpriced_events": summary_unpriced_events,
        "unpriced_tokens": summary_unpriced_tokens,
        "unpriced_models": sorted(summary_unpriced_models),
        "prefix_fallback_events": summary_prefix_fallback_events,
        "prefix_fallback_models": sorted(summary_prefix_fallback_models),
    }

    return {
        "version": 1,
        "generated_at": _utc_iso(),
        "repo_name": root.name,
        "filters": {
            "epic": epic_filter,
            "card": card_filter,
            "include_private": bool(include_private),
        },
        "rows": rows,
        "by_stage": by_stage,
        "summary": summary,
        "pricing_status": pricing_status,
        "pricing_warnings": pricing_warnings,
    }


build_finops_leaderboard = compute_finops_leaderboard


def _collect_private_terms(repo_root: Path | str | None) -> list[str]:
    if repo_root is None:
        return []
    root = Path(repo_root).expanduser().resolve()
    terms: set[str] = set()
    try:
        policy = cns_privacy.load_privacy_policy(root)
        for pat in policy.get("force_private_streams") or []:
            clean = str(pat or "").strip().strip("*")
            if len(clean) >= 3:
                terms.add(clean)
        storage_root = str(policy.get("private_storage_root") or "").strip()
        if storage_root:
            terms.add(storage_root)
        for ps in cns_privacy.list_private_streams(root):
            for key in ("id", "title", "path", "epic_dir"):
                val = str(ps.get(key) or "").strip()
                if val and len(val) >= 3:
                    terms.add(val)
            ep_dir = str(ps.get("epic_dir") or "").strip()
            if ep_dir:
                terms.add(Path(ep_dir).name)
    except Exception:  # noqa: BLE001
        pass
    return sorted(terms, key=len, reverse=True)


def _sanitize_share_text(
    text: str,
    *,
    private_terms: list[str] | None = None,
    escape_pipes: bool = True,
) -> str:
    clean = cns_security.sanitize_untrusted_text(str(text or ""))
    clean = _UNIX_USER_PATH_RE.sub("[redacted-path]", clean)
    clean = _WIN_USER_PATH_RE.sub("[redacted-path]", clean)
    clean = _EOS_LOCAL_PATH_RE.sub("[redacted-local]", clean)
    for pat in _SHARE_SECRET_PATTERNS:
        clean = pat.sub("[redacted-secret]", clean)
    for term in private_terms or []:
        if term:
            clean = re.sub(re.escape(term), "[redacted-private]", clean, flags=re.IGNORECASE)
    return clean.replace("|", "/") if escape_pipes else clean


def format_usd_or_unmetered(
    value: float | int | None,
    *,
    has_telemetry: bool = True,
    decimals: int = 4,
    unmetered_label: str = "No telemetry",
) -> str:
    """Format a USD figure or return ``unmetered_label`` (never ``$0.000``) when telemetry is absent."""
    if not has_telemetry or value is None or isinstance(value, bool):
        return unmetered_label
    try:
        num = float(value)
    except (TypeError, ValueError):
        return unmetered_label
    if not math.isfinite(num):
        return unmetered_label
    if decimals < 0:
        return f"${num:g}"
    return f"${num:.{decimals}f}"


def _row_has_cost_telemetry(row: dict[str, Any]) -> bool:
    if row.get("has_cost_telemetry") is False:
        return False
    if row.get("has_cost_telemetry") is True:
        return True
    return row.get("verified_cost_usd") is not None or row.get("cost_per_verified_card_usd") is not None


def format_leaderboard_text(leaderboard: dict[str, Any]) -> str:
    """Render honest CLI text for ``cns usage leaderboard`` without masking unmetered rows as ``$0``."""
    data = leaderboard if isinstance(leaderboard, dict) else {}
    rows = [r for r in (data.get("rows") or []) if isinstance(r, dict)]
    summary = data.get("summary") if isinstance(data.get("summary"), dict) else {}
    sum_ch = summary.get("cache_hit_pct")
    sum_ch_str = f"{float(sum_ch):.1f}%" if isinstance(sum_ch, (int, float)) and not isinstance(sum_ch, bool) else "—"
    lines = [f"SwarmCNS FinOps Leaderboard ({len(rows)} group(s), cache_hit={sum_ch_str})"]
    if summary.get("has_cost_telemetry") is False and (
        _nonneg_int(summary.get("total_verified_cards")) > 0 or rows
    ):
        lines.append("  cost_telemetry: No telemetry (costs hidden instead of $0)")
    up_events = _nonneg_int(summary.get("unpriced_events"))
    up_tokens = _nonneg_int(summary.get("unpriced_tokens"))
    if up_events > 0:
        up_models = summary.get("unpriced_models") or []
        models_note = f" models={', '.join(str(m) for m in up_models)}" if up_models else ""
        lines.append(f"  unpriced_usage: events={up_events} tokens={up_tokens}{models_note}")
    pf_events = _nonneg_int(summary.get("prefix_fallback_events"))
    if pf_events > 0:
        pf_models = summary.get("prefix_fallback_models") or []
        pf_note = f" models={', '.join(str(m) for m in pf_models)}" if pf_models else ""
        lines.append(f"  prefix_fallback: events={pf_events}{pf_note}")
    for row in rows:
        row_tel = _row_has_cost_telemetry(row)
        fp_rate = row.get("first_pass_verify_rate")
        fp_str = f"{float(fp_rate):.1%}" if isinstance(fp_rate, (int, float)) else "n/a"
        cpc_str = format_usd_or_unmetered(
            row.get("cost_per_verified_card_usd"),
            has_telemetry=row_tel,
            decimals=4,
            unmetered_label="No telemetry",
        )
        v_cost_str = format_usd_or_unmetered(
            row.get("verified_cost_usd"),
            has_telemetry=row_tel,
            decimals=4,
            unmetered_label="No telemetry",
        )
        r_cost_str = format_usd_or_unmetered(
            row.get("rework_cost_usd"),
            has_telemetry=row_tel,
            decimals=4,
            unmetered_label="No telemetry",
        )
        u_cost_str = format_usd_or_unmetered(
            row.get("unattributed_cost_usd"),
            has_telemetry=row_tel,
            decimals=4,
            unmetered_label="No telemetry",
        )
        cs_sum = row.get("cost_source_summary") if isinstance(row.get("cost_source_summary"), dict) else {}
        src_label = "No telemetry" if not row_tel else str(cs_sum.get("primary") or "unattributed")
        ch_pct = row.get("cache_hit_pct")
        ch_str = f"{float(ch_pct):.1f}%" if isinstance(ch_pct, (int, float)) and not isinstance(ch_pct, bool) else "—"
        extra_unpriced = ""
        if _nonneg_int(row.get("unpriced_events")) > 0:
            extra_unpriced = f" unpriced_tokens={_nonneg_int(row.get('unpriced_tokens'))}"
        lines.append(
            f"  {row.get('model_family', '?')}/{row.get('tool', '?')} ({row.get('model', '?')}) "
            f"verified_cards={row.get('verified_cards', 0)} "
            f"cost_per_card={cpc_str} "
            f"verified_cost={v_cost_str} "
            f"rework_cost={r_cost_str} "
            f"unattributed_cost={u_cost_str} "
            f"tokens={row.get('total_tokens', 0)} cache_hit={ch_str} first_pass={fp_str} source={src_label}{extra_unpriced}"
        )
    return "\n".join(lines) + "\n"


def format_usage_show_text(
    repo_root: Path | str,
    summary: dict[str, Any],
    quotas: dict[str, Any],
    *,
    ledger_path: str = "",
    card_budget_eval: dict[str, Any] | None = None,
) -> str:
    """Render honest CLI text for ``cns usage show`` without masking unmetered/unpriced usage as ``$0``."""
    has_tel = summary.get("has_cost_telemetry_24h")
    events_24h = _nonneg_int(summary.get("events_24h"))
    if has_tel is False and events_24h > 0:
        cost_24_str = "No telemetry"
    elif has_tel is False and events_24h == 0:
        cost_24_str = "No telemetry"
    else:
        cost_24_str = format_usd_or_unmetered(
            summary.get("cost_usd_24h"),
            has_telemetry=True,
            decimals=-1,
            unmetered_label="No telemetry",
        )
    max_daily_cost = quotas.get("max_daily_cost_usd")
    cap_daily_cost = f"${max_daily_cost}" if max_daily_cost is not None else "unlimited"
    lines = [
        f"SwarmCNS Rolling 24h Usage ({repo_root})",
        f"  claims_24h:   {summary.get('claims_24h', 0)} (cap={quotas.get('max_cards_per_day') or 'unlimited'})",
        f"  tokens_24h:   {summary.get('tokens_24h', 0)} (cap={quotas.get('max_daily_tokens') or 'unlimited'})",
        f"  cost_usd_24h: {cost_24_str} (cap={cap_daily_cost})",
        f"  events_24h:   {events_24h} (ledger={ledger_path})",
    ]
    up_events = _nonneg_int(summary.get("unpriced_events_24h"))
    up_tokens = _nonneg_int(summary.get("unpriced_tokens_24h"))
    if up_events > 0:
        up_models = summary.get("unpriced_models_24h") or []
        models_note = f" models={', '.join(str(m) for m in up_models)}" if up_models else ""
        lines.append(f"  unpriced_24h: events={up_events} tokens={up_tokens}{models_note}")
    if card_budget_eval is not None:
        cu = card_budget_eval["usage"]
        cl = card_budget_eval["limits"]
        cap_cost_str = f"${cl['max_cost_usd']:g}" if cl.get("max_cost_usd") is not None else "unlimited"
        cap_wall_str = f"{cl['max_wall_minutes']:g}m" if cl.get("max_wall_minutes") is not None else "unlimited"
        lines.extend([
            f"Card Budget ({card_budget_eval['card_uid']} — status={card_budget_eval['status']}):",
            f"  tokens:       {cu['tokens']} (cap={cl.get('max_tokens') or 'unlimited'})",
            f"  cost_usd:     ${cu['cost_usd']:g} (cap={cap_cost_str})",
            f"  wall_minutes: {cu['wall_minutes']:g}m (cap={cap_wall_str})",
            f"  on_exceed:    {card_budget_eval['effective_on_exceed']}",
        ])
    return "\n".join(lines) + "\n"


def format_usage_record_text(
    event: dict[str, Any],
    summary: dict[str, Any],
    *,
    cost_source: str = "",
    pricing_warnings: list[str] | None = None,
) -> str:
    """Render honest CLI text for ``cns usage record`` when an event or 24h rollup is unpriced."""
    ev_unpriced = _event_is_unpriced(event)
    ev_cost_str = (
        "unpriced (No telemetry)"
        if ev_unpriced
        else format_usd_or_unmetered(event.get("cost_usd"), has_telemetry=True, decimals=-1)
    )
    sum_tel = summary.get("has_cost_telemetry_24h") is not False
    sum_cost_str = format_usd_or_unmetered(
        summary.get("cost_usd_24h"),
        has_telemetry=sum_tel,
        decimals=-1,
        unmetered_label="No telemetry",
    )
    src_note = f" cost_source={cost_source}" if cost_source else ""
    out = (
        f"recorded usage: tokens={_nonneg_int(event.get('tokens'))} cost_usd={ev_cost_str}{src_note} "
        f"(24h totals: tokens={_nonneg_int(summary.get('tokens_24h'))}, cost={sum_cost_str})"
    )
    if pricing_warnings:
        out += "\n" + "\n".join(f"WARN: {w}" for w in pricing_warnings)
    return out + "\n"


def format_share_card(
    leaderboard: dict[str, Any],
    repo_root: Path | str | None = None,
    anonymize: bool = True,
    include_repo_name: bool = False,
) -> str:
    """Render a privacy-sanitized Markdown FinOps share card safe for public posting."""
    data = leaderboard
    if repo_root is not None:
        filters = data.get("filters") if isinstance(data.get("filters"), dict) else {}
        if filters.get("include_private", True):
            data = compute_finops_leaderboard(
                repo_root,
                epic_filter=filters.get("epic"),
                card_filter=filters.get("card"),
                include_private=False,
            )

    private_terms = _collect_private_terms(repo_root)
    raw_repo = str(data.get("repo_name") or "").strip()
    if include_repo_name and raw_repo:
        repo_label = _sanitize_share_text(raw_repo, private_terms=private_terms)
    elif anonymize and raw_repo:
        slug = hashlib.sha256(raw_repo.encode("utf-8")).hexdigest()[:8]
        repo_label = f"anonymized-{slug}"
    else:
        repo_label = "anonymized"

    pricing_status = data.get("pricing_status") if isinstance(data.get("pricing_status"), dict) else {}
    pricing_badge = str(pricing_status.get("cost_source") or "estimated_fallback")
    if pricing_status.get("is_stale"):
        pricing_badge = f"{pricing_badge} (stale)"

    summary = data.get("summary") if isinstance(data.get("summary"), dict) else {}
    total_n = _nonneg_int(summary.get("total_verified_cards"))
    rows = [r for r in (data.get("rows") or []) if isinstance(r, dict)]

    lines = [
        "### SwarmCNS Empirical FinOps Leaderboard",
        f"- **Repository:** {repo_label} · **Sample:** n={total_n} verified cards · **Pricing:** `{pricing_badge}`",
    ]
    if total_n < DEFAULT_MIN_SAMPLE_CARDS:
        lines.append(
            f"- **Sample Advisory:** Low sample size (`n={total_n}`; recommend `n>={DEFAULT_MIN_SAMPLE_CARDS}` verified cards)."
        )
    if summary.get("has_cost_telemetry") is False and (total_n > 0 or rows):
        lines.append(
            "- **Cost Telemetry:** No telemetry (unmetered/unpriced events; costs hidden instead of $0)."
        )
    lines.extend([
        "",
        "| Tool / Model | Verified Cards | Cost / Card | Verified Cost | Rework Cost | 1st-Pass Verify | Retry Loop | Median Cycle | Source |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ])

    if not rows:
        lines.append("| *(no verified usage events yet)* | 0 | — | — | — | n/a | 0% | n/a | No telemetry |")
    else:
        for row in rows:
            tool = _sanitize_share_text(str(row.get("tool") or "unknown"), private_terms=private_terms)
            model = _sanitize_share_text(str(row.get("model") or "unknown"), private_terms=private_terms)
            label = f"{tool} / {model}" if model != tool else tool
            v_cards = _nonneg_int(row.get("verified_cards"))
            row_has_tel = _row_has_cost_telemetry(row)
            cpc_str = format_usd_or_unmetered(
                row.get("cost_per_verified_card_usd"),
                has_telemetry=row_has_tel,
                decimals=3,
                unmetered_label="—",
            )
            v_cost_str = format_usd_or_unmetered(
                row.get("verified_cost_usd"),
                has_telemetry=row_has_tel,
                decimals=3,
                unmetered_label="—",
            )
            r_cost_str = format_usd_or_unmetered(
                row.get("rework_cost_usd"),
                has_telemetry=row_has_tel,
                decimals=3,
                unmetered_label="—",
            )
            fp = row.get("first_pass_verify_rate")
            fp_str = f"{float(fp) * 100:.0f}%" if isinstance(fp, (int, float)) else "n/a"
            rl = _nonneg_float(row.get("retry_loop_rate"))
            rl_str = f"{rl * 100:.0f}%"
            cyc = row.get("median_cycle_seconds")
            cyc_str = f"{float(cyc):.1f}s" if isinstance(cyc, (int, float)) else "n/a"
            cs_sum = row.get("cost_source_summary") if isinstance(row.get("cost_source_summary"), dict) else {}
            raw_primary = "No telemetry" if not row_has_tel else str(cs_sum.get("primary") or "unattributed")
            if raw_primary == "unmetered":
                raw_primary = "No telemetry"
            cs_primary = _sanitize_share_text(raw_primary, private_terms=private_terms)
            lines.append(
                f"| {label} | {v_cards} | {cpc_str} | {v_cost_str} | {r_cost_str} | {fp_str} | {rl_str} | {cyc_str} | {cs_primary} |"
            )

    unattr_usd = _nonneg_float(summary.get("unattributed_cost_usd"))
    est_usd = _nonneg_float(summary.get("estimated_cost_usd"))
    if unattr_usd > 0.0 or est_usd > 0.0:
        lines.append(
            f"\n*Unattributed / In-Progress Spend:* ${unattr_usd:.3f} · *Estimated-Rate Spend:* ${est_usd:.3f}"
        )
    up_events = _nonneg_int(summary.get("unpriced_events"))
    up_tokens = _nonneg_int(summary.get("unpriced_tokens"))
    if up_events > 0:
        lines.append(
            f"\n*Unpriced Telemetry:* {up_events} event(s) ({up_tokens} tokens with no matching rate; excluded from USD totals)"
        )

    rendered = "\n".join(lines) + "\n"
    return _sanitize_share_text(rendered, private_terms=private_terms, escape_pipes=False)


def record_explicit_usage(
    repo_root: Path | str,
    *,
    kind: str = "usage",
    card_uid: str = "",
    tokens: int | None = None,
    input_tokens: int = 0,
    output_tokens: int = 0,
    cache_read_tokens: int = 0,
    cache_write_tokens: int = 0,
    cache_creation_tokens: int = 0,
    cost_usd: float | None = None,
    actor: str = "",
    tool: str = "",
    model: str = "",
    model_family: str = "",
    runner: str = "",
    wall_seconds: float = 0.0,
    stage: str = "",
    session_id: str = "",
    claim_epoch: int = 0,
    attempt_outcome: str = "active",
    source_fingerprint: str = "",
    acus: float = 0.0,
    now_epoch: float | None = None,
    cost_source: str | None = None,
) -> dict[str, Any]:
    """Record an explicit FinOps usage event (including finite ``acus >= 0``)."""
    _validate_nonneg_finite_acus(acus)
    try:
        import cns_finops_parsers
    except ImportError:  # pragma: no cover - package-relative fallback
        from . import cns_finops_parsers
    return cns_finops_parsers.record_explicit_usage(
        repo_root,
        kind=kind,
        card_uid=card_uid,
        tokens=tokens,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cache_read_tokens=cache_read_tokens,
        cache_write_tokens=cache_write_tokens,
        cache_creation_tokens=cache_creation_tokens,
        cost_usd=cost_usd,
        actor=actor,
        tool=tool,
        model=model,
        model_family=model_family,
        runner=runner,
        wall_seconds=wall_seconds,
        stage=stage,
        session_id=session_id,
        claim_epoch=claim_epoch,
        attempt_outcome=attempt_outcome,
        source_fingerprint=source_fingerprint,
        acus=acus,
        now_epoch=now_epoch,
        cost_source=cost_source,
    )


__all__ = [
    "DEFAULT_MIN_SAMPLE_CARDS",
    "DEFAULT_PRICING_EFFECTIVE_DATE",
    "DEFAULT_PRICING_FALLBACK",
    "DEFAULT_PRICING_STALE_AFTER_DAYS",
    "FINOPS_ATTRIBUTION_GATE_DECISIONS",
    "REWORK_ATTEMPT_OUTCOMES",
    "VALID_ATTEMPT_OUTCOMES",
    "VALID_BILLING_MODES",
    "VALID_COST_SOURCES",
    "archive_pruned_events",
    "attribute_event_to_card",
    "build_card_claim_window_index",
    "build_finops_leaderboard",
    "check_pricing_staleness",
    "compute_cache_hit_metrics",
    "compute_finops_leaderboard",
    "discover_active_session_id",
    "estimate_event_cost",
    "evaluate_finops_attribution_gate",
    "finops_rollup_path",
    "format_leaderboard_text",
    "format_share_card",
    "format_usage_record_text",
    "format_usage_show_text",
    "format_usd_or_unmetered",
    "global_pricing_path",
    "has_archived_fingerprint",
    "load_archived_fingerprints",
    "load_finops_rollup",
    "load_pricing_table",
    "local_pricing_path",
    "record_explicit_usage",
    "reprice_unpriced_records",
    "resolve_model_family",
    "resolve_model_pricing",
    "summarize_unpriced_and_prefix_models",
]
