"""Single source of truth for the shipped SwarmCNS framework version."""

from __future__ import annotations

from typing import Any

CNS_VERSION = "2.4.1"
EOS_VERSION = CNS_VERSION

CNS_WHATS_NEW: dict[str, Any] = {
    "version": CNS_VERSION,
    "headline": "MCP Claim Overlap Warnings, Prominent strict_path_locks Docs, Export source_id Stamps & 3-Shard Fast CI",
    "highlights": [
        "MCP `cns_claim` & CLI `cns claim --json` now return structured `warnings` on cross-worktree or shared-additive path overlaps (alongside CLI stderr), and `strict_path_locks: true` / `--strict-paths` is documented prominently across README, Quick Start, CLI Reference, and Installation.",
        "Compact PRIV-06-safe `source_id` provenance stamps (`<repo_id>@<short_sha>:<artifact>`) added to repo-exiting outputs (`cns check-pr`, `cns brief`, `cns recall`, `cns digest`, `cns replay`, and `cns site export-public`).",
        "CI speedups (`--dist worksteal` + 3 LPT-balanced macOS shards) plus Light-vs-Full onboarding doc polish across all 14 front-door translations.",
    ],
    "release_url": f"https://github.com/swarmcns/swarmcns/releases/tag/v{CNS_VERSION}",
}
