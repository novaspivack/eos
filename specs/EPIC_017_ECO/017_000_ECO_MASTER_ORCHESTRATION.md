# 017_000_ECO — Master Orchestration: EOS v1.2.0 (Universal Ecosystem Bridges)

> **Live State:** Live card status, active claims, and dependency DAG live exclusively in `_eos/STATE.md`, `_eos/work/<ID>.md`, and `_eos/generated/DAG.md` (never duplicate checkboxes here).

## Goal

Ship **EOS `v1.2.0`** connecting EOS cleanly to the broader automation, IDE, engineering, mobile, and scientific ecosystems — while keeping EOS core **100% zero-dependency (`Python 3.10+` stdlib + `PyYAML`), offline-first, and zero-trust**:

1. **Universal Signed Outbound Webhooks (`epic.py notify`) & Inbound GitHub `repository_dispatch` Intake (`examples/ci/eos-intake.yml`):** Unlocks **Zapier, IFTTT, n8n, Make, Slack, Discord, Telegram, and PagerDuty** with one stdlib engine (local-only `.eos-local/webhooks.yaml`, `0600`, `https://`-only, SSRF-hardened, `X-EOS-Signature-256` HMAC-SHA256) and zero open laptop ports.
2. **Official EOS Antigravity Plugin & Multi-IDE Bundle (`plugins/antigravity-eos/` + `scripts/install_plugin.py`):** 1-click installable plugin bundling `eos mcp serve --profile cos`, on-demand EOS workflow skill, and lightweight pointer rule for Antigravity, plus installers/configs for Claude Code, Cursor, and Codex.
3. **GitHub Issues & PR Two-Way Bridge (`modules/github_bridge/` + `examples/ci/eos-github-bridge.yml`):** Syncs labeled GitHub Issues ↔ EOS cards (`BUG-*` / `S*-*`) and formats `epic.py verify` receipts & card summaries for PR comments.
4. **Two-Way Mobile Approval Relay, Linear/Jira Sync Recipes & OpenResearch (`orx`) Interop (promoted from `IDE-06`):** Complete copy-ready recipes (`examples/integrations/`) and 3 new operational handbooks (`WEBHOOKS_AND_AUTOMATION_BRIDGES_HANDBOOK.md`, `IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md`, `OPENRESEARCH_AND_SCIENTIFIC_SWARMS_HANDBOOK.md`), raising the library to **25 handbooks**.

## Authoritative Spec

- [017_001_ECO_ECOSYSTEM_BRIDGES_SPEC.md](017_001_ECO_ECOSYSTEM_BRIDGES_SPEC.md) — Security invariants, webhook engine schema & SSRF protections, Antigravity/multi-IDE plugin manifest, `github_bridge` module & Actions intake templates, integration recipes, handbooks, and `v1.2.0` ship gate.

## Wave & Parallelism Plan

| Wave | Cards | Parallelism | Disjoint File Ownership | Gate |
| :--- | :--- | :--- | :--- | :--- |
| **Wave 1 (Core Primitives)** | `S1-01`, `S1-02`, `S1-03` | 3 parallel workers | `S1-01`: `framework/eos_webhooks.py`, test · `S1-02`: `plugins/antigravity-eos/`, `scripts/install_plugin.py`, test · `S1-03`: `examples/ci/eos-{intake,github-bridge}.yml`, `modules/github_bridge/`, test | `G1` |
| **Wave 2 (CLI/MCP Hooks + Handbooks)** | `S2-01`, `S2-02` | 2 parallel workers | `S2-01`: `framework/{epic,eos_config,eos_mcp,eos_orchestrator}.py`, `scripts/check_eos_invariants.py`, test · `S2-02`: 3 new handbooks + `examples/integrations/` | `G2` |
| **Wave 3 (Docs Sync, Cold Verifier & Release)** | `S3-01` | Coordinator + cold `@verifier` | `eos_version.py`, `EOS_ASSISTANT_KNOWLEDGE.md`, `CHANGELOG.md`, `README.md`, `QUICKSTART.md`, `docs/{FAQ,INSTALLATION,VERIFICATION,handbooks/README}.md`, `specs/EOS_HOME.md`, green CI, tag `v1.2.0`, GitHub Release & Discussion `#5` | `G3` |

## Standing Invariants

- **Zero external dependencies:** Core `framework/`, `scripts/`, and `modules/github_bridge/` remain strictly Python 3.10+ stdlib + `PyYAML`.
- **Zero-trust webhook security:** Webhook URLs and signing secrets live ONLY in gitignored `.eos-local/webhooks.yaml` (or `~/.eos/webhooks.yaml`, mode `0600`) — never tracked in Git. Default `https://`-only + SSRF IP checks blocking private/loopback/link-local addresses unless explicitly opted in; external inbound webhooks NEVER bypass local consent or `~/.eos/master_policy.yaml`.
- **Zero network overhead by default:** When no `webhooks.yaml` exists, EOS performs zero outbound HTTP calls.
- **Universal public-safe content:** Zero machine-local paths or source-project names in any tracked file.
