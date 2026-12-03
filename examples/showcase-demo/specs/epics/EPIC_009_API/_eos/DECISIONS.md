# Control Plane REST, gRPC & Streaming Gateway — Decisions

Append-only architectural rulings for `EPIC_009_API`.

## D-20261015-01 — Protobuf-first internal & gRPC schemas with generated OpenAPI

- **date/time (ET):** 2026-10-15 11:10
- **by:** Maintainer Council
- **decision:** Author all control-plane contracts in Protobuf and generate REST/OpenAPI bindings automatically.
- **verbatim:** none recorded
- **rationale:** Prevents wire drift between Python/TS SDKs, CLI, and server handlers.
- **supersedes:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** 009_001_API_GATEWAY §1

## D-20261017-02 — Token-bucket rate limiting with Retry-After headers

- **date/time (ET):** 2026-10-17 11:22
- **by:** devon-okafor
- **decision:** Enforce per-tenant burst & sustained limits at the gateway with standard RFC 9110 headers.
- **verbatim:** none recorded
- **rationale:** Protects control-plane availability under noisy-neighbor spikes.
- **supersedes:** []
- **source:** 009_001_API_GATEWAY §1
