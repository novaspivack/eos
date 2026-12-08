# 017_001_ECO — EOS v1.2.0 Universal Ecosystem Bridges Specification

## 1. Universal Outbound Signed Webhooks (`S1-01`, `S2-01`)

### 1.1 Local-Only Configuration (`.eos-local/webhooks.yaml` or `~/.eos/webhooks.yaml`)
- Strictly **gitignored / local-only** (`0600` recommended; `eos_webhooks.py` refuses loading webhook secrets from repo-tracked config files so webhook URLs/tokens can never be committed to Git).
- Schema:
  ```yaml
  schema_version: 1
  enabled: true
  timeout_seconds: 10
  allow_private_urls: false
  targets:
    - id: zapier-alerts
      url: https://hooks.zapier.com/hooks/catch/123456/abcdef/
      format: zapier          # generic | zapier | ifttt | slack | discord
      events: [needs_human_decision, budget_exceeded, paused, sentinel_ready]
      secret_env: EOS_WEBHOOK_SECRET_ZAPIER   # optional env var for X-EOS-Signature-256 HMAC-SHA256
      enabled: true
  ```
- Supported event names: `needs_human_decision`, `budget_exceeded`, `circuit_breaker_tripped`, `paused`, `resumed`, `card_done`, `gate_closed`, `sentinel_ready`, `stale_evidence_detected`, `custom`.

### 1.2 Security & SSRF Protections (`framework/eos_webhooks.py`)
- Pure stdlib (`urllib.request`, `urllib.parse`, `hmac`, `hashlib`, `ipaddress`, `socket`, `json`).
- `validate_webhook_url(url, *, allow_private=False)`:
  - Requires `https://` scheme (rejects `http://`, `file://`, `ftp://`, `gopher://`, empty host).
  - Resolves/validates IP addresses via `ipaddress` and blocks loopback (`127.0.0.0/8`, `::1`), RFC1918 private (`10/8`, `172.16/12`, `192.168/16`), link-local/cloud metadata (`169.254.0.0/16`, `fe80::/10`), and multicast/reserved ranges unless `allow_private=True` is explicitly set in local config.
  - Redacts query strings and path tokens when logging deliveries to `.eos-local/webhook_log.jsonl` (mode `0600`) or CLI output.
- Payload signing: When `secret_env` is configured and set in the environment, computes `X-EOS-Signature-256: sha256=<hex>` over exact UTF-8 JSON request bytes.
- Payload formatters:
  - `generic`: `{schema_version, event, repo_id, epic, card, actor, summary, timestamp, metadata}`
  - `zapier`: flat top-level JSON fields optimized for Zapier Catch Hook field mapping
  - `ifttt`: `{value1: "[EOS] <event>", value2: "<summary>", value3: "<repo>/<epic>/<card>"}`
  - `slack`: `{text: "...", blocks: [...]}`
  - `discord`: `{content: "..."}`

### 1.3 CLI & Event Hooks (`S2-01`)
- `epic.py notify status [--json]` — displays configured local webhook targets (URLs redacted), enabled state, and recent delivery counts without making network calls.
- `epic.py notify test [--target <id>] [--dry-run] [--json]` — sends (or dry-run previews) a `custom` test payload.
- `epic.py notify send --event <EVENT> [--epic <DIR>] [--card <ID>] [--message "..."] [--target <id>] [--dry-run] [--json]` — dispatches an event payload.
- Non-blocking, fail-safe optional hook calls (strict no-op when no `webhooks.yaml` exists; webhook failure NEVER breaks core EOS commands!) from: `board pause` (`paused`), `board resume` (`resumed`), `inbox add` (`needs_human_decision`), `sentinel set --status READY` (`sentinel_ready`), `CardBudgetExceededError` (`budget_exceeded`), and `orchestrator tick` escalations (`needs_human_decision` / `circuit_breaker_tripped`).
- Read-only MCP tool `eos_notify_status` exposed in `readonly`, `cos`, and `full` profiles (returns redacted target metadata + recent delivery stats; zero network calls, zero secret exposure).

---

## 2. Official EOS Antigravity Plugin & Multi-IDE Bundle (`S1-02`)

### 2.1 Official Antigravity Plugin (`plugins/antigravity-eos/`)
- Self-contained plugin bundle following Antigravity plugin conventions:
  - `plugins/antigravity-eos/plugin.json`: `name: "eos"`, `version: "1.2.0"`, clean description, author, license (`AGPL-3.0`), pointing cleanly to bundled assets.
  - `plugins/antigravity-eos/assets/logo.svg`: crisp standalone SVG mark (zero external refs).
  - `plugins/antigravity-eos/mcp_config.json`: connects to `~/.eos/bin/eos mcp serve --profile cos` (out-of-repo Global Trusted CLI).
  - `plugins/antigravity-eos/skills/eos-workflow/SKILL.md`: concise, high-signal on-demand EOS execution, `/swarm`, and Program Orchestrator workflow skill (zero always-on context bloat).
  - `plugins/antigravity-eos/rules/AGENTS.md`: ultra-lean non-conflicting EOS pointer rule (passes `epic.py check-rules --strict` with zero `RL-01..RL-09` warnings!).

### 2.2 Multi-IDE Plugin Installer (`scripts/install_plugin.py`)
- Pure-stdlib CLI: `python3 scripts/install_plugin.py --target antigravity|claude|cursor|codex [--prefix <DIR>] [--dry-run] [--upgrade] [--json]`
- For `antigravity`: installs `plugins/antigravity-eos/` cleanly into `~/.gemini/config/plugins/eos/` (never overwriting without `--upgrade`; warns if `~/.eos/bin/eos` isn't installed yet).
- For `claude`, `cursor`, `codex`: installs or outputs clean user-scoped MCP + skill/rule snippets without ever clobbering existing user files.

---

## 3. Inbound `repository_dispatch` Intake & GitHub Issues/PR Two-Way Bridge (`S1-03`, `S2-01`)

### 3.1 Inbound Webhook Intake (`examples/ci/eos-intake.yml`)
- Copy-paste GitHub Action listening to `repository_dispatch` (`types: [eos-intake]`) so Zapier, IFTTT, Make, n8n, Stripe, Sentry, or Typeform can push work into a private or public EOS repo **with zero open ports on any developer's machine**:
  - Sanitizes & fences untrusted external text (`<untrusted_external_intake>`).
  - Supports `mode: card | inbox | snapshot`: creates a new `todo` card (marked `created_by: external-webhook`, never auto-approved for execution in `multi_user` mode!), adds an `OWNER_INBOX` entry, or pins an `epic.py snapshot` artifact, then commits & pushes cleanly with `concurrency: cancel-in-progress: false` (serialized queue so concurrent dispatches don't race).

### 3.2 Optional `github_bridge` Module (`modules/github_bridge/` + `examples/ci/eos-github-bridge.yml`)
- Registered in `KNOWN_MODULES` in `framework/eos_config.py` (opt-in via `scripts/install.py --with-module github_bridge`, packaged by `scripts/install_global.py`, verified by `scripts/check_eos_invariants.py` for zero-dep purity and zero cross-module imports!).
- CLI commands (`epic.py gh ...`, pure stdlib + `PyYAML`, operating cleanly on GitHub JSON payloads via `--from-file` / `--stdin` so 100% offline-testable with zero network calls in core):
  - `epic.py gh import-issue --epic <DIR> (--from-file <JSON> | --stdin) [--stage BUG|S1] [--dry-run] [--json]` — deterministically maps a GitHub Issue JSON payload into an EOS card (`external_refs: ["https://github.com/.../issues/N"]`, sanitized body, idempotent dedup by issue URL so re-importing updates rather than duplicating!).
  - `epic.py gh format-pr-comment --epic <DIR> --cards <ID1,ID2,...> [--json]` — renders a clean Markdown PR status & verification summary citing card statuses, SHA-256 `evidence_hashes`, and `epic.py verify` exit-code receipts.
  - `epic.py gh sync-plan --epic <DIR> (--from-file <JSON> | --stdin) [--json]` — compares an array of GitHub Issues against existing epic cards (`to_create`, `already_linked`, `closed_in_eos_open_in_gh`, `closed_in_gh_open_in_eos`) without mutating anything.
- Paired with copy-pasteable `examples/ci/eos-github-bridge.yml` GitHub Action (with `concurrency` + `permissions` least-privilege) wired to `issues` (`labeled`/`closed`) and `pull_request` events!

---

## 4. Ecosystem Integration Handbooks & Recipes (`S2-02`)

1. **`docs/handbooks/WEBHOOKS_AND_AUTOMATION_BRIDGES_HANDBOOK.md`** + `examples/integrations/` (`webhooks.example.yaml`, `n8n-eos-linear-sync.json`, `mobile-approval-relay.md`):
   - Step-by-step setup for **Zapier** (Catch Hook + GitHub `repository_dispatch`), **IFTTT** (Webhooks Maker), **n8n**, **Make**, **Slack**, **Discord**, **PagerDuty**.
   - **Two-Way Mobile Approval Relay (Telegram / Slack / WhatsApp via OpenClaw + MCP + Outbound Webhooks):** Approving Tier-3 escalations or triggering Pause/Resume from your phone while preserving strict Master Policy and cryptographic human attribution.
   - **Linear & Jira Bridge Recipes:** Mirroring Linear/Jira issues into EOS via n8n/Zapier + `repository_dispatch` and pushing EOS gate/card updates back via outbound webhooks.
2. **`docs/handbooks/IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md`:**
   - Installing the official **EOS Antigravity Plugin** + Claude Code / Cursor / Codex bundles (`scripts/install_plugin.py`), plus two-way **GitHub Issues ↔ EOS Cards & PR Verification Receipts** (`--with-module github_bridge` + `examples/ci/eos-github-bridge.yml`).
3. **`docs/handbooks/OPENRESEARCH_AND_SCIENTIFIC_SWARMS_HANDBOOK.md`** *(promoted from `IDE-06`)*:
   - Clean layer boundary between `alphaXiv/OpenResearch` (`orx`), arXiv/Zenodo literature pipelines, and EOS — wiring `~/.eos/bin/eos mcp serve --profile cos` alongside `orx`, pinning winning experiment metrics/artifacts via `epic.py snapshot` so newer runs automatically invalidate dependent paper claims (`stale --strict`), and combining with `modules/lean` & `modules/theory`.

---

## 5. Verification & `EOS v1.2.0` Release Gate (`S3-01`)

- All unit/integration tests pass (`tests/test_webhooks_v120.py`, `tests/test_ide_plugins_v120.py`, `tests/test_github_bridge_and_intake_v120.py`, `tests/test_notify_cli_and_hooks_v120.py`, plus full `pytest -q`).
- `scripts/check_eos_invariants.py` passes `0` (verifying `framework/eos_webhooks.py`, `modules/github_bridge/`, `scripts/install_plugin.py`, zero-dep purity, zero banned APIs, zero machine-local paths).
- `scripts/export_eos_tables_to_lean.py --check`, `epic.py check-rules --strict`, `epic.py stale --strict`, `epic.py validate --strict --epic examples/EPIC_001_DEM`, `epic.py validate --strict --epic specs/EPIC_017_ECO`, and `epic.py doctor --no-global --strict` all exit `0`.
- Cold cross-model `@verifier` audit passes (`0 P0`, `0 P1`, `0 P2`).
- Sync `EOS_VERSION = "1.2.0"` across `framework/eos_version.py`, `framework/EOS_ASSISTANT_KNOWLEDGE.md`, `CHANGELOG.md`, `README.md`, `QUICKSTART.md`, `docs/FAQ.md`, `docs/INSTALLATION.md`, `docs/handbooks/README.md` (`25` handbooks), `docs/VERIFICATION.md`, and `specs/EOS_HOME.md`.
- Run Pre-Push Last-Minute Directives Check (`epic.py board read --for coordinator --unread`), push to `origin/main`, confirm 5/5 green GitHub Actions CI, create & push immutable annotated tag `v1.2.0`, publish GitHub Release `v1.2.0` (Latest), update Discussion `#5`, and upgrade `~/.eos/trusted/`.
