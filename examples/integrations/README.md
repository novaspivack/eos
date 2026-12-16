# SwarmCNS™ Integration Recipes

Copy-ready, zero-dependency integration guides connecting coding IDEs, autonomous agent harnesses, code-graph tools, trackers, and Software Factory rooms to **SwarmCNS**.

## Table of Contents

1. [Native IDE & CLI Agent Integrations](#1-native-ide--cli-agent-integrations)
2. [Autonomous Harnesses, ACP & Cloud Workers](#2-autonomous-harnesses-acp--cloud-workers)
3. [Software Factory Rooms & Code-Graph Bridges](#3-software-factory-rooms--code-graph-bridges)
4. [Trackers, Webhooks & Bug Intake](#4-trackers-webhooks--bug-intake)

---

## 1. Native IDE & CLI Agent Integrations

Install the Global Trusted CLI once, then install any native IDE/client bundle (`antigravity`, `claude`, `cursor`, `codex`, `opencode`, `cline`, `roo`, `zed`, `goose`, `amp`) or configure `gemini-cli` (`--client gemini-cli`):

```sh
# 1. Install ~/.cns/trusted/ and ~/.cns/bin/cns (one-time)
python3 scripts/install_global.py

# 2. Install or upgrade all already-installed IDE plugin bundles
python3 scripts/install_plugin.py --target all --upgrade
```

| Guide | Covered Clients & Features |
| :--- | :--- |
| **[Zed, Block Goose & Sourcegraph Amp Setup](wave2-clients-cns-setup.md)** | Native `--client zed\|goose\|amp` and `--target zed\|goose\|amp` bundles, `.rules` / `.goosehints` / `AGENTS.md` markers, and `cns_trust` trap rules. |
| **[OpenCode Integration](opencode-cns-integration.md)** | `--target opencode`, `--client opencode` (`type: "local"`), `opencode.md` reversible markers, and `doctor` checks. |
| **[Cline & Roo Code Integration](cline-roo-cns-integration.md)** | `--target cline` / `--target roo`, `.clinerules` / `.roo/rules/cns.md` reversible markers, and `mcpServers.eos` setup. |
| **[Google Workspace Gemini & Gemini CLI](google-workspace-gemini-cns.md)** | `workspace.google.com/gemini` Studio Flows/Gems (`+cns-inbox`), `epic.py snapshot`, Apps Script `repository_dispatch`, and `--client gemini-cli`. |

[↑ Back to Top](#table-of-contents)

---

## 2. Autonomous Harnesses, ACP & Cloud Workers

| Guide | Covered Runtimes & Features |
| :--- | :--- |
| **[The Harness / Ghost Bot & ACP Editors](the-harness-and-acp.md)** | `EvolvingLMMs-Lab/the-harness`, Ghost Bot, and Zed ACP acting on SwarmCNS MCP with typed `effect_class` and `outcome_state`. |
| **[Agent Framework Interop Pack](agent-frameworks/README.md)** | Zero-core-dependency adapters for **LangGraph**, **CrewAI**, **Google ADK**, and **OpenAI Agents SDK** via `cns-mcp` (`2025-06-18`) and Autopilot worktree runners. |
| **[Local Docker/Colima Devcontainer QA Harness](devcontainer-qa/README.md)** | Ephemeral isolated Devcontainer QA sandbox harness (`cns qa-gate devcontainer`) plus generic deploy-preview and rollback receipt hooks. |
| **[Factory Droid & Google Jules](factory-and-jules.md)** | Generic `stdio` MCP (`--client generic`), `AGENTS.md`, `epic.py verify`, and `epic.py check-pr` GitHub PR Proof Gates. |
| **[Cognition Devin Integration](devin-cns-integration.md)** | Devin `AGENTS.md`, Pre-Tool/Pre-Push hooks, and explicit `--acus` FinOps usage tracking. |
| **[OpenHands & OpenHands Cloud](openhands-cns-integration.md)** | Kernel-verified container detection (`openhands-cloud`), `--client generic` MCP, and multi-VM Git-ref sync. |

[↑ Back to Top](#table-of-contents)

---

## 3. Software Factory Rooms & Code-Graph Bridges

| Guide | Covered Tools & Features |
| :--- | :--- |
| **[Alook & Discord Software Factory](alook-and-discord-factory.md)** | Live `#epic` rooms over `.cns-board/`, `cns_claim` / `epic.py verify --holdout` / `cns_check_pr_proof`, native worktrees, Typed Personas, and `<untrusted_peer_meta>` fencing. |
| **[Repomix, DeepWiki & LangGraph (+ Recall)](code-graph-repomix-deepwiki-langgraph.md)** | Hybrid FTS5 `cns recall` / `cns_recall_related`, privacy-filtered `cns://` MCP resources, and `cns snapshot` SHA-256 bundles. |
| **[Code-Graph & Agent Beacon Bridges](code-graph-cns-bridges.md)** | Companion `readonly` MCP resource bridge (`cns://decisions`, `cns://active-scope`, `cns://proof-packets`) for Repomix, DeepWiki, Agent Beacon, and LangGraph. |
| **[SuperPlane `Verified by SwarmCNS` Integration](superplane-verified-by-cns.md)** | Wire `eos-pr-proof` as a required PR check in `.superplane/main.yml`. |

[↑ Back to Top](#table-of-contents)

---

## 4. Trackers, Webhooks & Bug Intake

| Guide | Covered Workflows & Templates |
| :--- | :--- |
| **[Sentry & CI Bug Intake](sentry-ci-bug-intake.md)** | Automated `epic.py bug` / `cns_bug` intake from Sentry alerts and failing CI pipelines. |
| **[Trello, Linear, Notion & Salesforce Sync](trello-linear-salesforce-sync.md)** | Selective working-set `epic.py sync` workflows and synthetic JSON templates. |
| **[Mobile Approval Relay](mobile-approval-relay.md)** | Outbound webhook approval alerts with zero inbound open ports. |
| **[Jira JQL GitHub Actions Sync](jira-jql-cns-sync.yml)** | Ready-to-copy GitHub Actions workflow for scheduled Jira JQL import/export. |
| **[n8n Linear Sync Blueprint](n8n-cns-linear-sync.json)** | Importable n8n workflow verifying `X-SwarmCNS-Signature-256` webhooks and dispatching `repository_dispatch`. |
| **[Outbound Webhooks Example](webhooks.example.yaml)** | Starter `.cns-local/webhooks.yaml` template (`0o600`). |
| **[Email-to-Inbox Pull & Cloudflare Bridge](inbox-email-pull-automation.md)** | `<mailbox>+cns-inbox[-<repo>]@<domain>` pull, `cns intake sync-email`, `$0` 60s `--watch-inbox`, and `_cns/AUTOMATIONS.md` recipe. |
| **[Cloudflare Email Routing Worker](cloudflare-email-to-cns-inbox/README.md)** | Turnkey Cloudflare Email Worker (`worker.js`, `wrangler.toml.example`) with edge allowlist and HMAC-SHA256 replay protection. |
| **[Cloudflare Turnstile Contact Form](cloudflare-turnstile-contact-form/README.md)** | Accessible anti-bot static contact form + Cloudflare Worker (`siteverify`, per-IP rate limit, `<= 32 KiB` sanitization, HMAC-SHA256) routing to quarantined `#1 Inbox`. |
| **[Recurring SRE Ops Round Automation](sre-ops-round-automation.md)** | Read-only multi-plane `sre-ops-round` `_cns/AUTOMATIONS.md` schedule template and clean chat handoff protocol. |
| **[Hermes Plugin Catalog Entry](hermes-plugin-catalog-swarmcns.yaml)** | Community catalog metadata for the pure-stdlib Hermes SwarmCNS plugin. |

[↑ Back to Top](#table-of-contents)
