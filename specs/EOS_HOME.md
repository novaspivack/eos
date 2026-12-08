# EOS Home

Short project handoff for humans and AI agents working on the `novaspivack/eos` repository.

## Active Roadmap

1. **`specs/EPIC_020_GRD`** ([020_000_GRD_MASTER_ORCHESTRATION.md](EPIC_020_GRD/020_000_GRD_MASTER_ORCHESTRATION.md), 0/8 done) — *EOS `v1.4.0`: Strictly Private Local-Only Stream & Card Leak-Prevention Guardrails (`S1-01` / `IDE-12`), Reclaimed Card Dirty Worktree Diff Viewer across Dashboard/CLI/MCP (`S1-02` / `IDE-13`), First-Class Cognition Devin Integration (`S1-03` / `IDE-14`), Atomic Card Promotion & Cross-Epic Backlog Reconciliation Gate (`S1-04`), Dashboard UI + 14-language i18n (`S2-01`), 3 new zero-`sorry` Lean 4 proof modules + AST ratchets + chaos fuzzing (`S2-02`), and canonical + 8-language `v1.4.0` release (`S3-01`..`S3-02`)*.

**Next authorized action:** Execute `EPIC_020_GRD` Wave 1 (`S1-01`, `S1-02`, `S1-03`, `S1-04` — 4 parallel workers) when ready.

**Shipped Baseline:** **EOS `v1.3.1`** (`19/19` roadmap epics complete, **Official PyPI Package `epic-operating-system` (`eos` / `eos-mcp`) + Official MCP Registry PyPI `server.json` + Portable Agent Plugins v1.0.0 `plugins/agent-plugin/` + strict Antigravity Marketplace bundle**, **Selective Tracker & CRM Working-Set Bridge** `modules/trackers/` for Jira/Linear/Trello/Notion/Salesforce/Generic JSON, **Conversation Forking Safety** `ForkedSessionError`, **Transcript Retry-Loop Stall Detection** `reclaim.retry_loop_threshold`, **6-Ecosystem Marketplace Plugin Wrappers + Antigravity `PreInvocation` Automatic Live Directive Push Hook + race-free `board ack --up-to`**, **8-language flag-switcher front-door docs** `README.md` + `QUICKSTART.md` under `docs/i18n/` + **14-language Dashboard UI** with permanent dynamic all-language CI ratchet, **14 Lean 4 modules / 107 public `decide` theorems**, **4 TLA+ models / 8 Fixed+Buggy configs**, `7` official optional modules, **26 handbooks**, `43` FAQs, and `CLA.md` dual-licensing).

## Completed Roadmap Epics

1. **`specs/EPIC_019_TRK`** ([019_000_TRK_MASTER_ORCHESTRATION.md](EPIC_019_TRK/019_000_TRK_MASTER_ORCHESTRATION.md), 8/8 done) — *EOS `v1.3.0`: Selective Working-Set Tracker & CRM Bridge (`modules/trackers/`: Jira incl. ADF, Linear, Trello, Notion, Salesforce/HubSpot CRM, Generic JSON with `--limit 25`/`100` caps, `<= 4 KB` thin cards, `<untrusted_external>` fencing, fail-closed PII blocking, and `epic.py sync export-status`), Conversation Forking Safety (`Antigravity v2.39.0` `/fork` — `ForkedSessionError` `session_id` fencing + Fork-Aware rules), Transcript Retry-Loop Stall Detection (`reclaim.retry_loop_threshold`, bounded 64 KB JSONL tail inspection), 6-Ecosystem Marketplace Plugin Wrappers + Antigravity `PreInvocation` Automatic Live Directive Push Hook + race-free `board ack --up-to` + CLI directive banners, Permanent Dynamic All-Language Dashboard UI i18n Ratchet (`14` UI languages + `KNOWN_MODULES`), 3 new zero-`sorry` Lean 4 proof modules (`14` modules / `107` public `decide` theorems), 26th handbook, 43 FAQs, and 8-language high-visibility flag-switcher front-door `docs/i18n/` sync*.

2. **`specs/EPIC_018_DOC`** ([018_000_DOC_MASTER_ORCHESTRATION.md](EPIC_018_DOC/018_000_DOC_MASTER_ORCHESTRATION.md), 9/9 done) — *EOS `v1.2.1`: Multi-Language Front-Door Docs (`README.md` + `QUICKSTART.md` in `zh-CN`, `ja`, `ko`, `es`, `pt-BR`, `de`, `fr` under `docs/i18n/` with 1-line language bar, Official IDE Plugins vs. Repo Install section across all 8 languages, and CI-enforced SHA-256/BiDi/link/anchor/CLI ratchets) + Multi-IDE Plugin Staleness Detection (`DOC-10`), `.eos-plugin.json` stamps, `install_plugin.py --target all --upgrade`, and `install_global.py --upgrade --upgrade-plugins`*.

2. **`specs/EPIC_017_ECO`** ([017_000_ECO_MASTER_ORCHESTRATION.md](EPIC_017_ECO/017_000_ECO_MASTER_ORCHESTRATION.md), 6/6 done) — *EOS `v1.2.0`: Universal Ecosystem Bridges — Signed Outbound Webhooks (`framework/eos_webhooks.py`, `epic.py notify`, MCP `eos_notify_status`) & Zero-Port Inbound GitHub `repository_dispatch` Intake (`examples/ci/eos-intake.yml`), Official Antigravity & Multi-IDE Plugin Bundle (`plugins/antigravity-eos/` + `scripts/install_plugin.py`), Optional `github_bridge` Module (`modules/github_bridge/`, `epic.py gh`, `examples/ci/eos-github-bridge.yml`), 3 New Ecosystem Handbooks (`25` total) + `examples/integrations/` Recipes (Zapier/IFTTT/n8n/Make/Slack/Discord/Mobile Approval Relay/Linear/Jira/OpenResearch), 2 New Lean 4 Proof Modules (`WebhookSsrfMatrix.lean` + `SkepticDoneGateMatrix.lean`, 11 modules / 86 theorems), Doctor `DOC-09`, Global-Rule Auto-Audit, Portfolio Placeholder Label Fix, Upgraded Local Chat Assistant & Dual-License `CLA.md`*.

2. **`specs/EPIC_016_I18`** ([016_000_I18_MASTER_ORCHESTRATION.md](EPIC_016_I18/016_000_I18_MASTER_ORCHESTRATION.md), 7/7 done) — *EOS `v1.1.0`: 14-Language Dashboard Localization (`en`, `es`, `fr`, `de`, `pt`, `ja`, `zh`, `zh-TW`, `ar`, `ko`, `hi`, `it`, `nl`, `he`, 1,525 keys each) with Always-Available Settings Switcher & Full RTL Support, Multi-Monitor Pop-Out & Dock-Back Tabs + `BroadcastChannel` Sync, Direct-to-Live-Swarm Messaging (`board post --to-epic`) & Zero-Token Reactive Wakeup (`board watch --wake-on-message`), Program Orchestrator & Autonomous Bot Fleet Handbooks (22 guides), `docs/AGENT_PERMISSIONS.md` + Grok Bot Guide, Solo Team Members Dedup, and Live Chrome `1440×900 @2x` Visual QA*.

2. **`specs/EPIC_015_UX2`** (`specs/EPIC_015_UX2/015_000_UX2_MASTER_ORCHESTRATION.md`, 7/7 done) — *Dashboard `v1.0.8` Present-First Auto-Follow Focus & ET/UTC Recency Fix, Progress Map Present-First Ordering & `Jump to Now`, Kanban `Recently Added` Column & Truncated Pills, Custom Kanban Streams Create/Delete/Reassign CRUD, Zero-Occlusion Floating EOS Assistant FAB, and Live Chrome 2x Visual QA*.

1. **`specs/EPIC_013_V10`** (`specs/EPIC_013_V10/013_000_V10_MASTER_ORCHESTRATION.md`, 4/4 done) — *EOS `v1.0.0` Ship Gate: 5 New Zero-`sorry` Lean 4 Matrices (9 total / 74 theorems), 2 New TLA+ Models (4 total / 8 configs), Extended AST Ratchets, Full-Read Docs/Handbooks/Runbooks, Carbon Cross-Model Audit (`PASS`), Retina Screenshot Refresh & Release*.
2. **`specs/EPIC_012_UIV`** (`specs/EPIC_012_UIV/012_000_UIV_MASTER_ORCHESTRATION.md`, 6/6 done) — *Dashboard IA Overhaul (6 Core Tabs + Dynamic Modules Dropdown), 3-Mode Live Visual Progress Map (`Subway Map` | `Completion Grid` | `Gantt Timeline`) + 1-Click Embed Dialog, Multi-Repo Portfolio, Sentinels/Orchestrator/Rules/Applications/Template Picker, Cost/Time Rollup & `1440x900 @2x` Chrome Visual QA*.
3. **`specs/EPIC_014_ORC`** (`specs/EPIC_014_ORC/014_000_ORC_MASTER_ORCHESTRATION.md`, 4/4 done) — *Metaswarm Master Orchestrator, Monotonic Policy Engine (`~/.eos/master_policy.yaml` → Parent → Project), Worktree Conflict Adjudication, Skeptical QA & Recursive Agent-Leader Escalation Trees*.
4. **`specs/EPIC_011_COM`** (`specs/EPIC_011_COM/011_000_COM_MASTER_ORCHESTRATION.md`, 4/4 done) — *Community Swarm Applications, Allowlist-Only Public Progress Export & Zero-CDN Embeddable Widget Bundle (`eos-widget.js` `<eos-progress-map>` + `embed.html` + Apply Button)*.
5. **`specs/EPIC_010_LEN`** (`specs/EPIC_010_LEN/010_000_LEN_MASTER_ORCHESTRATION.md`, 5/5 done) — *Large-Scale Lean 4 Proof Swarm Module (`modules/lean/`: Interface-First DAG Partitioning, Anti-Vacuity/Axiom/Load-Bearing Auditor, Fast-Prover/Smart-Reviewer Pipeline & Lakefile RCE Scanner)*.
6. **`specs/EPIC_009_MOD`** (`specs/EPIC_009_MOD/009_000_MOD_MASTER_ORCHESTRATION.md`, 5/5 done) — *Composable Optional Modules (`experiments` + Karpathy AutoResearch Ratchet, `releases`, `ops` + PII Guard & Trusted Module Installer)*.
7. **`specs/EPIC_008_BPL`** (`specs/EPIC_008_BPL/008_000_BPL_MASTER_ORCHESTRATION.md`, 5/5 done) — *Templates, Nested-Loop Blueprints, Optional UI Highlight Decks & Module Core Foundation*.
8. **`specs/EPIC_007_MCP`** — *Zero-Dependency Local MCP Server for Chief of Staff & Agentic Orchestrators (`v0.9.0`)* (4/4 done).
9. **`specs/EPIC_006_TRB`** — *Trusted Base, Supply-Chain Verification, Hardened Invites, SETI@home Anti-Freeloading Quotas & Joiner Sandbox (`v0.8.0`)* (6/6 done).
10. **`specs/EPIC_002_SEC`** — *Metaswarm Security Hardening, Multi-User Trust, Lock-Free Sync & Device Capacity Guardrails* (7/7 done).
11. **`specs/EPIC_003_SYN`** — *Live Kanban Queue-Sync, Pause-Mode Check-Ins, Crash Recovery & Multi-User Directive Resolution* (6/6 done).
12. **`specs/EPIC_004_UXG`** — *Dashboard Human Inbox Rail, Chronology Timeline, ETag/Cache Scaling, Screenshot/JSON Export, Governance UI & Open-Source Polish* (7/7 done).
13. **`specs/EPIC_005_FVR`** — *Architectural Hardening, Formal Verification (TLA+ / Lean 4), Chaos Fuzzing, 50-Epic Scale Benchmarks & Final README/QUICKSTART Architecture Pass* (5/5 done).
14. **`specs/EPIC_001_EOS`** — Core EOS v0.1 → v0.6.2 + Consumer CI Validation Template (`14/14` done).

## Local Dashboard & Validation

```bash
python3 framework/epic.py site serve --writable --port 8765
python3 -m pytest -q
python3 framework/epic.py stale --strict
```
