"""Single source of truth for the shipped SwarmCNS framework version."""

from __future__ import annotations

from typing import Any

CNS_VERSION = "2.5.0"
EOS_VERSION = CNS_VERSION

CNS_WHATS_NEW: dict[str, Any] = {
    "version": CNS_VERSION,
    "headline": "Opt-In Zero-Noise Upstream Drift Radar, Graduated Auto-Maintenance, Weekly Live-SDK Canary CI & 14-Locale Dashboard Radar",
    "highlights": [
        "Opt-in, default-OFF Upstream Drift Radar (`cns upstream init|check|ack|status|sweep` and read-only MCP `cns_upstream_status`) monitors external CLIs, protocols, APIs, and zero-dep adapters without duplicating Dependabot/Renovate, suppressing clean patch noise and enforcing hard core-boundary locks backed by Lean 4 `#78`.",
        "Graduated periodic maintenance (`report_only`, `approve_pr`, `autopilot_patch`) deduplicates actionable drift into quarantined `#1 Inbox` cards (`cns next`) and isolated Draft PR plans, paired with a `$0` wake-on-alert sidecar and weekly isolated Live-SDK Canary CI (`LangGraph`, `CrewAI`, `Google ADK`, `OpenAI Agents SDK`).",
        "14-locale RTL-safe Dashboard Settings & Overview Upstream Drift Radar cards (`2,712` UI keys) with 1-click Dry-Run Check and Acknowledge actions, plus Ubuntu CI timing and worktree lock hardening.",
    ],
    "release_url": f"https://github.com/swarmcns/swarmcns/releases/tag/v{CNS_VERSION}",
}
