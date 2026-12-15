"""Single source of truth for the shipped SwarmCNS framework version."""

from __future__ import annotations

from typing import Any

CNS_VERSION = "2.3.2"
EOS_VERSION = CNS_VERSION

CNS_WHATS_NEW: dict[str, Any] = {
    "version": CNS_VERSION,
    "headline": "Unified Next-Batch Triage Audit, Reviewed-vs-Draft Working Notes & Dashboard Upgrade Banner",
    "highlights": [
        "Unified `cns next` triage audit across quarantined intake, follow-ons, closeouts, and ranked ready work.",
        "Explicit `draft` vs `reviewed` working-note badges and `cns recall --reviewed-only` filtering.",
        "Offline dismissible Dashboard What's New banner and Experiments hardware platform filter.",
    ],
    "release_url": f"https://github.com/swarmcns/swarmcns/releases/tag/v{CNS_VERSION}",
}
