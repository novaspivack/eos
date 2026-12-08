# Plan — EPIC_017_ECO (EOS v1.2.0)

## Stages & Gates

- **Stage `S1` (Core Ecosystem Primitives — Wave 1, 3 parallel workers):**
  - `S1-01` — Universal Outbound Signed Webhooks (`framework/eos_webhooks.py`) & SSRF/HMAC test suite.
  - `S1-02` — Official EOS Antigravity Plugin (`plugins/antigravity-eos/`) & Multi-IDE installer (`scripts/install_plugin.py`).
  - `S1-03` — Inbound `repository_dispatch` Intake Action (`examples/ci/eos-intake.yml`), GitHub Issues/PR Two-Way Bridge module (`modules/github_bridge/`) & Action (`examples/ci/eos-github-bridge.yml`).
  - **Gate `G1`:** `S1-01`, `S1-02`, `S1-03` merged, verified via `epic.py verify`, and passing `check_eos_invariants.py`.
- **Stage `S2` (CLI/MCP Hooks + Integration Handbooks — Wave 2, 2 parallel workers):**
  - `S2-01` — Wire `epic.py notify` CLI, non-blocking event hooks (`pause`/`resume`/`inbox`/`sentinel`/`budget`/`orchestrator`), MCP `eos_notify_status`, and register `github_bridge` in `KNOWN_MODULES`.
  - `S2-02` — Author 3 operational handbooks (`WEBHOOKS_AND_AUTOMATION_BRIDGES_HANDBOOK.md`, `IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md`, `OPENRESEARCH_AND_SCIENTIFIC_SWARMS_HANDBOOK.md` promoted from `IDE-06`) + `examples/integrations/` recipes (Zapier, IFTTT, n8n, Make, Slack, Discord, Mobile Approval Relay, Linear/Jira, OpenResearch).
  - **Gate `G2`:** `S2-01` and `S2-02` merged, verified via `epic.py verify`, and all CLI/MCP/module/handbook tests green.
- **Stage `S3` (Docs Sync, Cold Verifier & `v1.2.0` Release — Wave 3):**
  - `S3-01` — Full README/QUICKSTART/FAQ/INSTALLATION/25-handbook index sync, cold cross-model `@verifier` audit, full verification suite, Pre-Push Last-Minute Directives Check, green 5/5 CI, tag `v1.2.0`, GitHub Release (Latest), Discussion `#5`, and `~/.eos/trusted/` upgrade.
  - **Gate `G3`:** Full suite green, 5/5 CI green, `v1.2.0` live on GitHub Releases & Discussions, `EPIC_017_ECO` marked `status: complete`.
