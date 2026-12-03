# Python & TypeScript Agent Authoring SDKs — Decisions

Append-only architectural rulings for `EPIC_010_SDK`.

## D-20261026-01 — Zero-magic explicit step boundaries in both SDKs

- **date/time (ET):** 2026-10-26 11:10
- **by:** Maintainer Council
- **decision:** Require every side-effecting call to be wrapped in an explicit @step / step() boundary.
- **verbatim:** none recorded
- **rationale:** Makes deterministic replay guarantees obvious and auditable for developers.
- **supersedes:** []
- **standing:** true
- **reviewed_by_owner:** yes
- **source:** 010_001_SDK_PYTHON §1

## D-20261028-02 — Shared cross-language conformance fixture suite

- **date/time (ET):** 2026-10-28 11:22
- **by:** soren-lindqvist
- **decision:** Maintain one language-agnostic JSON fixture suite executed by both Python and TypeScript CI.
- **verbatim:** none recorded
- **rationale:** Prevents subtle serialization or retry divergence between SDKs.
- **supersedes:** []
- **source:** 010_001_SDK_PYTHON §1
