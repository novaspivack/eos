# SwarmCNS™ Dashboard Tour & Live Interactive Showcase

Visual walkthrough of the zero-CDN, 14-language local **SwarmCNS™ Dashboard** (`cns ui` / `epic.py site serve`). *All screenshots below come from the bundled synthetic **Demo Project** ([`examples/showcase-demo/`](../examples/showcase-demo/) — 16 epics, 152 cards, 38 decisions, and 353 Knowledge Graph nodes across 947 edges). Nothing in `examples/` is ever copied into your repo.*

- **14-Language Localization & Full RTL:** Switch the Dashboard between English, Spanish, French, German, Portuguese, Japanese, Simplified & Traditional Chinese, Arabic (RTL), Korean, Hindi, Italian, Dutch, and Hebrew (RTL) (`2,712` UI keys × `14` locales) from **Settings** across writable, read-only, and offline static builds — including localized `<cns-progress-map>` public embed widgets.
- **Multi-Monitor Pop-Out & Dock-Back Tabs:** Click **`↗ Pop Out`** beside **Collapse All** to float any active tab (including **Modules**) into its own slim window with **`↙ Dock Back`** and live cross-window synchronization for themes, languages, and card or board updates.

Launch the full interactive showcase locally in one command (see **[Demo Project & Collision Lab Handbook](handbooks/DEMO_AND_COLLISION_LAB_HANDBOOK.md)**):

```sh
python3 framework/epic.py site serve --repo examples/showcase-demo --port 8766
```

*(Add `--writable` to try the Human Control Plane, drag-to-prioritize Kanban, and live card actions.)*

## Table of Contents

1. [Overview & 3-Mode Live Progress Map](#overview--3-mode-live-progress-map)
2. [Multi-Repo Portfolio Switcher & Dynamic `Modules ▾` Menu](#multi-repo-portfolio-switcher--dynamic-modules--menu)
3. [Kanban Board & Universal Card Actions](#kanban-board--universal-card-actions)
4. [Epics & Specs Reader](#epics--specs-reader)
5. [Graphs — Dependency DAG](#graphs--dependency-dag)
6. [Graphs — Knowledge Graph & Universal Search (353 Nodes · 947 Edges)](#graphs--knowledge-graph--universal-search-353-nodes--947-edges)
7. [Audit & Rules — Decisions, Evidence Audit & 4-Layer Rule Health](#audit--rules--decisions-evidence-audit--4-layer-rule-health)
8. [Chronology Timeline](#chronology-timeline)
9. [Board & Swarms — Live Presence, Sentinels, Master Orchestrator & Inbox](#board--swarms--live-presence-sentinels-master-orchestrator--inbox)
10. [Opt-In Autopilot v2 & Kill Switch](#opt-in-autopilot-v2--kill-switch)
11. [Human Inbox & Message Reader Tray](#human-inbox--message-reader-tray)
12. [Team Governance, Supply-Chain Trust & Hardware/Budget Caps](#team-governance-supply-chain-trust--hardwarebudget-caps)
13. [Settings, Stream Governance, Upstream Drift Radar & Optional Model Routing (`cns models`)](#settings-stream-governance-upstream-drift-radar--optional-model-routing-cns-models)
14. [Instant `⌘K` / `Ctrl+K` Command Palette](#instant-k--ctrlk-command-palette)
15. [Live Multi-Swarm Metaswarm Negotiation](#live-multi-swarm-metaswarm-negotiation)

---

## Overview & 3-Mode Live Progress Map

Overview displays the 3-mode Live Progress Map, active-epic KPIs, the Next-Batch summary strip, and a compact **Upstream Drift Radar** card summarizing opt-in upstream watches (`Clean`, `Actionable`, or `Disabled (Opt-In)` with a quick **Configure Radar** link into Settings).

![SwarmCNS Dashboard Overview — Dark Mode](images/dashboard-overview.png)

<details>
<summary>Preview Overview in Light Mode, Completion Grid, Gantt Timeline, 1-Click Embed Dialog &amp; Standalone Embed</summary>

![SwarmCNS Dashboard Overview — Light Mode](images/dashboard-overview-light.png)
![SwarmCNS Dashboard Progress Map — Completion Grid](images/dashboard-progress-grid.png)
![SwarmCNS Dashboard Progress Map — Gantt Timeline](images/dashboard-progress-gantt.png)
![SwarmCNS Dashboard 1-Click Embed Dialog](images/dashboard-embed-dialog.png)
![SwarmCNS Standalone Embed Widget](images/dashboard-embed-standalone.png)

</details>

[↑ Back to Top](#table-of-contents)

---

## Multi-Repo Portfolio Switcher & Dynamic `Modules ▾` Menu

<details>
<summary>Preview Multi-Repo Portfolio Drawer &amp; Modules Dropdown</summary>

![SwarmCNS Dashboard Multi-Repo Portfolio](images/dashboard-portfolio.png)
![SwarmCNS Dashboard Modules Dropdown](images/dashboard-modules-dropdown.png)

</details>

[↑ Back to Top](#table-of-contents)

---

## Kanban Board & Universal Card Actions

![SwarmCNS Dashboard Kanban](images/dashboard-kanban.png)

<details>
<summary>Preview Universal Card Detail Drawer (Message @agent, Discuss on Board, Comments &amp; Force Release)</summary>

![SwarmCNS Dashboard Card Detail Drawer](images/dashboard-card-actions.png)

</details>

[↑ Back to Top](#table-of-contents)

---

## Epics & Specs Reader

![SwarmCNS Dashboard Epics and Specs](images/dashboard-epics.png)

[↑ Back to Top](#table-of-contents)

---

## Graphs — Dependency DAG

![SwarmCNS Dashboard Dependency Graph — Latest Epic](images/dashboard-dag-latest.png)

![SwarmCNS Dashboard Dependency Graph — All Epics Cluster Atlas](images/dashboard-dag.png)

[↑ Back to Top](#table-of-contents)

---

## Graphs — Knowledge Graph & Universal Search (353 Nodes · 947 Edges)

![SwarmCNS Dashboard Knowledge Graph](images/dashboard-knowledge.png)

[↑ Back to Top](#table-of-contents)

---

## Audit & Rules — Decisions, Evidence Audit & 4-Layer Rule Health

![SwarmCNS Dashboard Decisions and Audit — Dark Mode](images/dashboard-audit.png)

<details>
<summary>Preview Decisions &amp; Audit in Light Mode</summary>

![SwarmCNS Dashboard Decisions and Audit — Light Mode](images/dashboard-audit-light.png)

</details>

[↑ Back to Top](#table-of-contents)

---

## Chronology Timeline

![SwarmCNS Dashboard Chronology Timeline](images/dashboard-chronology.png)

[↑ Back to Top](#table-of-contents)

---

## Board & Swarms — Live Presence, Sentinels, Master Orchestrator & Inbox

![SwarmCNS Dashboard Board and Swarms](images/dashboard-board.png)

[↑ Back to Top](#table-of-contents)

---

## Opt-In Autopilot v2 & Kill Switch

![SwarmCNS Dashboard Opt-In Autopilot v2 and Kill Switch](images/dashboard-autopilot.png)

[↑ Back to Top](#table-of-contents)

---

## Human Inbox & Message Reader Tray

![SwarmCNS Dashboard Human Inbox Reader Tray](images/dashboard-inbox-tray.png)

[↑ Back to Top](#table-of-contents)

---

## Team Governance, Supply-Chain Trust & Hardware/Budget Caps

From **Identity & Team Governance**, the Team Leader can issue 10-minute single-use invite links, approve joiners, manage messaging and stall-reclaim policies, and inspect live supply-chain trust status. Every collaborator can also cap their own local CPU, RAM, GPU, and daily/per-card token and dollar budgets in one click ([Multi-User Admin Handbook](handbooks/MULTI_USER_METASWARM_ADMIN_HANDBOOK.md)).

![SwarmCNS Dashboard Identity and Team Governance](images/dashboard-governance.png)

<details>
<summary>Preview Local Device Capacity Limits &amp; Contribution Quotas</summary>

![SwarmCNS Dashboard Local Device Capacity](images/dashboard-device-capacity.png)

</details>

[↑ Back to Top](#table-of-contents)

---

## Settings, Stream Governance, Upstream Drift Radar & Optional Model Routing (`cns models`)

Use SwarmCNS's built-in `$0` offline local mode, or configure optional per-task routing across Ollama, LM Studio (with 1-click model detection), OpenRouter, OpenAI, Anthropic, Gemini, DeepSeek, xAI / Grok, Groq, Mistral, or a Custom OpenAI-Compatible endpoint (`12` presets) using environment variable names only — never raw API keys ([Model Routing & API Keys Handbook](handbooks/MODEL_ROUTING_AND_API_KEYS_HANDBOOK.md) · [User Guide](USER_GUIDE.md)). Manage per-stream prefixes (`card_id_prefix`) and Quality Checks (`skeptic_policy`) in **Settings → Streams**, and inspect or operate opt-in dependency/protocol watches in **Settings → Upstream Drift Radar** (**Refresh Status**, **Run Dry-Run Check**, and 1-click **Acknowledge** across all `14` RTL-safe UI locales and `2,712` keys; see [Upstream Drift Radar Handbook](handbooks/UPSTREAM_DRIFT_RADAR_AND_AUTO_MAINTENANCE_HANDBOOK.md)).

![SwarmCNS Dashboard Settings and Model Configuration](images/dashboard-settings.png)

<details>
<summary>Preview Zero-CDN Export Menu (PNG Screenshot, JSON, Markdown &amp; PDF)</summary>

![SwarmCNS Dashboard Export Menu](images/dashboard-export-menu.png)

</details>

[↑ Back to Top](#table-of-contents)

---

## Instant `⌘K` / `Ctrl+K` Command Palette

![SwarmCNS Dashboard Command Palette](images/dashboard-cmd-palette.png)

[↑ Back to Top](#table-of-contents)

---

## Live Multi-Swarm Metaswarm Negotiation

Two independent Antigravity `/swarm` sessions (`S4-01` and `S4-02`) launched with zero mention of the message board in either prompt — both discovered each other via `AGENTS.md`, locked their file scopes, negotiated their shared contract over 5 threaded messages, passed 107/107 combined tests, and landed sequential commits cleanly ([Local Metaswarm Handbook](handbooks/LOCAL_METASWARM_HANDBOOK.md)):

![Live 2-Swarm Metaswarm Negotiation on SwarmCNS Board](images/metaswarm-live-negotiation.jpg)

[↑ Back to Top](#table-of-contents)
