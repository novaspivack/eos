"""Single source of truth for the shipped SwarmCNS framework version."""

from __future__ import annotations

from typing import Any

CNS_VERSION = "2.3.3"
EOS_VERSION = CNS_VERSION

CNS_WHATS_NEW: dict[str, Any] = {
    "version": CNS_VERSION,
    "headline": "Utility-Confirmed Hebbian GraphRAG Traversal Hardening & Lean 4 #73 Signal Gate",
    "highlights": [
        "Stops GraphRAG echo-chamber self-reinforcement: query-time Hebbian boosts now apply only to directly matched anchor-to-anchor co-activations.",
        "Adds a 15-minute privacy-partitioned recall exposure window confirmed when cards, specs, or decisions are actually opened (CLI, MCP, Dashboard) or cited on release.",
        "Eliminates internal anchor-only caller noise and formally verifies the 64-state traversal signal gate in Lean 4 (#73, 73 modules / 638 public theorems, 0 sorry).",
    ],
    "release_url": f"https://github.com/swarmcns/swarmcns/releases/tag/v{CNS_VERSION}",
}
