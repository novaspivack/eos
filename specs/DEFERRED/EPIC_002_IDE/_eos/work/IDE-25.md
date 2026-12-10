---
id: IDE-25
title: "Hardened Streamable-HTTP MCP Transport (127.0.0.1 + Bearer/Cloudflare Access), owner_readonly Profile, Audit/Rate-Limit & Private Snapshot Push Exporter"
stage: IDE
lane: null
gate: null
status: moved
moved_to: "EPIC_030_V19/S3-02e"
owner: null
depends_on: []
decisions: []
spec: []
evidence: []
tags: [idea, mcp, http-transport, cloudflare-tunnel, cloudflare-access, owner-readonly, grokbot, remote-agents, lean4, v1.9.1]
created: "2026-12-09"
created_by: owner
updated: "2026-12-09"
---

# IDE-25 — Hardened Streamable-HTTP MCP Transport, `owner_readonly` Profile & Private Snapshot Push

## Scope

Enable cloud-hosted trusted personal assistants and remote AI agents (Grokbot, Claude Web/Mobile, OpenAI Connectors, Devin Cloud) to read live EOS board state, private `#1 Inbox` triage items, and coordinator messages **without desktop "Allow once" popups and without compromising EOS's zero-trust privacy boundaries**:

1. **Loopback Streamable-HTTP MCP Transport (`framework/eos_mcp_http.py`, pure stdlib `http.server`):** `eos mcp serve --transport http --host 127.0.0.1 --port <p> --profile readonly|owner_readonly|inbox_only|cos|full` with constant-time bearer-token auth (`0o600`), per-token rate limiting, append-only `0o600` JSONL audit log, and fail-closed non-loopback bind guard.
2. **Dedicated `owner_readonly` MCP Profile (`framework/eos_mcp.py`):** Keeps default `readonly` strictly `exclude_private=True`, while providing an explicit opt-in owner-only read-only profile exposing private `#1 Inbox` (`INB-*`), live `.eos-board/` coordinator messages, and `v1.9.0` GitHub Issues/Discussions triage state with trust tiers intact and zero write/claim/merge capability.
3. **Cloudflare Tunnel + Cloudflare Access Recipe (`examples/integrations/cloudflare-tunnel-remote-mcp.md`)** exposing `127.0.0.1:<port>` at `mcp.epicos.dev` with zero open host ports and service-token auth.
4. **Private Snapshot Push Fallback & Local Email Bridge Setup (`epic.py site export-snapshot --include-private` + `epic.py intake init-local`)** for zero-server private GitHub snapshot sync and 1-command `.eos-local/inbox_bridge.yaml` configuration.

## Acceptance

- Promoted directly into `EPIC_031_HRD/S2-06` (`EOS v1.9.1`) with formal Lean 4 proof (`McpHttpAuthGateMatrix.lean` in `S4-01`) and live HTTP MCP Stranger Wheel E2E (`S4-02`).

## Key facts

- Promoted immediately into `EPIC_031_HRD` (`v1.9.1`) per Project Owner ruling so remote/cloud assistants get prompt-free live board reads cleanly in `v1.9.1`.

## History

- 2026-12-09 20:56 ET — created and immediately promoted (`status: moved`, `moved_to: EPIC_031_HRD/S2-06`) into `EPIC_031_HRD` (`EOS v1.9.1`).

## Remaining

- Tracked in `EPIC_031_HRD/S2-06`.
