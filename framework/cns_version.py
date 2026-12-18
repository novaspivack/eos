"""Single source of truth for the shipped SwarmCNS framework version."""

from __future__ import annotations

from typing import Any

CNS_VERSION = "2.5.2"
EOS_VERSION = CNS_VERSION

CNS_WHATS_NEW: dict[str, Any] = {
    "version": CNS_VERSION,
    "headline": "Privacy, Trust & Audit Hardening Patch",
    "highlights": [
        "Private-reference checks now cover every card relationship field, match exact private card and epic IDs, and redact private IDs in CI logs as `private-ref:<sha8>`.",
        "Privacy, publish-audit and git-hook gates fail closed: unparseable config is blocked, hooks check the staged and pushed content, and `audit-public --strict` blocks on truncated or shallow history.",
        "Safer secret scrubbing and tooling: ReDoS-safe `age` key patterns, fail-closed visibility handling, and `ssh-keygen` resolved from trusted system paths (including NixOS and Linuxbrew).",
    ],
    "release_url": f"https://github.com/swarmcns/swarmcns/releases/tag/v{CNS_VERSION}",
}
