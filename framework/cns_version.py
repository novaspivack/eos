"""Single source of truth for the shipped SwarmCNS framework version."""

from __future__ import annotations

from typing import Any

CNS_VERSION = "2.4.0"
EOS_VERSION = CNS_VERSION

CNS_WHATS_NEW: dict[str, Any] = {
    "version": CNS_VERSION,
    "headline": "Two-Tier Preflight Gate, Light-vs-Full Adoption, Swarm Scale & Provenance, Agent Framework Interop & Devcontainer QA",
    "highlights": [
        "Two-Tier Batch & Cross-Epic Preflight Coherence Gate (`cns preflight` + MCP `cns_preflight_check`, <200ms Tier 1 Light default ON, Tier 2 Deep opt-in, deterministic `preflight_ok:<sha>` receipts, and 14-locale Dashboard Settings controls).",
        "Light-vs-Full Adoption & Ergonomics (`cns init --profile light|full`, reversible `cns upgrade-profile`, quiet dismissible JIT hints + cross-model discoverability, `cns today` / `find --since`, output provenance coverage + unlinked-tail report, `reads_paths` + opt-in `stale --rerun`, CoW worktree seeding, shared additive hub paths, and reclaim snapshot provenance + Keep/Discard UI).",
        "Zero-dependency Agent Framework Interop Pack (LangGraph, CrewAI, Google ADK, OpenAI Agents SDK), Local Docker/Colima Devcontainer QA Sandbox Harness + generic deploy-preview/rollback receipt hooks, and 4 new Lean 4 formal proofs (#74-#77, 77 modules, 0 sorry).",
    ],
    "release_url": f"https://github.com/swarmcns/swarmcns/releases/tag/v{CNS_VERSION}",
}
