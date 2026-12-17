"""Nous Research Hermes Agent plugin entrypoint for SwarmCNS.

Thin, zero-dependency wrapper around the Global Trusted SwarmCNS CLI MCP server
(``~/.cns/bin/cns mcp serve --profile <profile>``). Performs zero monkey-patching
and zero network imports.
"""

from __future__ import annotations

from typing import Any

PLUGIN_NAME = "cns"
PLUGIN_VERSION = "2.5.1"
DEFAULT_COMMAND = "~/.cns/bin/cns"
VALID_PROFILES: tuple[str, ...] = ("core", "readonly", "owner_readonly", "inbox_only", "cos", "full")


def get_mcp_server_config(profile: str = "cos", repo: str | None = None) -> dict[str, Any]:
    """Return the stdio MCP server configuration dict for ``cns mcp serve``."""
    clean_profile = str(profile or "").strip().lower()
    if clean_profile not in VALID_PROFILES:
        raise ValueError(
            f"Unsupported SwarmCNS MCP profile {profile!r}; expected one of {', '.join(VALID_PROFILES)}"
        )
    args = ["mcp", "serve", "--profile", clean_profile]
    if repo is not None and str(repo).strip():
        args.extend(["--repo", str(repo).strip()])
    return {
        "name": PLUGIN_NAME,
        "transport": "stdio",
        "command": DEFAULT_COMMAND,
        "args": args,
        "profile": clean_profile,
    }


def register(ctx: Any = None, *, profile: str = "cos", repo: str | None = None) -> dict[str, Any]:
    """Register the SwarmCNS stdio MCP server on a Hermes plugin context if provided."""
    mcp_cfg = get_mcp_server_config(profile=profile, repo=repo)
    if ctx is not None:
        register_fn = getattr(ctx, "register_mcp_server", None)
        if callable(register_fn):
            register_fn(PLUGIN_NAME, mcp_cfg)
        elif isinstance(ctx, dict):
            servers = ctx.setdefault("mcp_servers", {})
            if isinstance(servers, dict):
                servers[PLUGIN_NAME] = mcp_cfg
    return {
        "name": PLUGIN_NAME,
        "version": PLUGIN_VERSION,
        "mcp_server": mcp_cfg,
    }
