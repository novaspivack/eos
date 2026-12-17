"""Single source of truth for the shipped SwarmCNS framework version."""

from __future__ import annotations

from typing import Any

CNS_VERSION = "2.5.1"
EOS_VERSION = CNS_VERSION

CNS_WHATS_NEW: dict[str, Any] = {
    "version": CNS_VERSION,
    "headline": "Native OpenCode TS Hooks, FinOps Prompt Cache Hit % & Auto-Attribution, Opt-In Auto-Import IDE Costs & Always-On Dashboard Service",
    "highlights": [
        "Native zero-dependency OpenCode lifecycle hooks plugin (`plugins/opencode-swarmcns/cns.ts`, installed via `scripts/install_plugin.py --target opencode`) brings `tool.execute.before` card-guard and live `.cns-board/` directive & follow-on radar parity to OpenCode, backed by `cns doctor` (`DOC-10`) and `cns verify-repo` supply-chain auditing.",
        "Vendor-accurate FinOps Prompt Cache Hit % metrics (Antigravity, Claude Code, Codex without double-counting) across `cns usage leaderboard --json` and 14-locale Dashboard FinOps KPI + table columns, plus automatic IDE session-ID & unambiguous claim-window card attribution and `gemini-4-hydrogen-tiered-high` (+ sibling tiered Gemini 4) pricing.",
        "Strictly opt-in (default OFF) Dashboard Settings Auto-Import IDE Costs toggle (`finops.auto_ingest_enabled`) with cooldown-throttled repo-scoped `POST /api/finops/ingest`, plus opt-in loopback-only `cns site service install|uninstall|status|restart` (`launchd`/`systemd --user`) with graceful auto-restart during `~/.cns` upgrades and pinned-IP remote transport hardening.",
    ],
    "release_url": f"https://github.com/swarmcns/swarmcns/releases/tag/v{CNS_VERSION}",
}
