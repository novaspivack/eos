# Pass-1 Fidelity & Completeness Audit: External Connectors, APIs, LLM Providers, MCP/ACP, Plugins & Packaging (`S1-02`)

**Owner:** `audit-connectors`  
**Card:** `specs/EPIC_031_HRD/_eos/work/S1-02.md`  
**Scope:** Cold, read-only audit of all external connectors, upstream API bridges, CI/GitHub Actions, webhooks, email/web intake, FinOps parsers, LLM chat providers, MCP/ACP servers & client presets, OS service management, IDE plugins, and packaged wheel artifacts — with concrete flesh-out and contract-test plans for **`S2-02`**, **`S2-05`**, and **`S2-07`**.

---

## 1. Executive Scorecard

| Surface | Audited Files | Verdict | P0 | P1 | P2 | Target Remediation |
| :--- | :--- | :--- | :---: | :---: | :---: | :--- |
| **Trackers & Observability** | `modules/trackers/{__init__.py,hooks.py,bridge.py,observability.py,TRACKERS_RULES.md}` | Partial / Drift | 0 | 7 | 2 | `S2-02` |
| **GitHub Bridge & CI/Actions** | `modules/github_bridge/`, `actions/eos-proof-check/action.yml`, `.github/workflows/`, `examples/ci/` | Broken Live Endpoint + Template Bugs | 2 | 5 | 2 | `S2-02` |
| **Webhooks & FinOps Parsers** | `framework/eos_webhooks.py`, `framework/eos_finops_parsers.py` | Security/Accounting Drift | 0 | 5 | 2 | `S2-02` |
| **Email Intake & Cloudflare Bridges** | `framework/eos_intake.py`, `examples/integrations/cloudflare-email-to-eos-inbox/`, `examples/integrations/` | Broken E2E Protocol + Missing Turnstile | 2 | 4 | 1 | `S2-02`, `S2-05` |
| **Email-to-CoS & Service Daemon** | `framework/eos_email_cos.py`, `framework/epic.py`, missing `framework/eos_service.py` | Critical Hot-Loop + macOS-Only + Unwired | 3 | 3 | 1 | `S2-07` |
| **LLM Chat Store & Providers** | `framework/eos_chat_store.py`, `framework/eos_control.py` | Missing Presets + Cloudflare/Reasoning Bugs | 0 | 5 | 2 | `S2-02` |
| **MCP (stdio + HTTP) & ACP** | `framework/eos_mcp.py`, `framework/eos_mcp_http.py`, `framework/eos_acp.py`, `framework/eos_clients.py`, `framework/eos_init.py` | ACP Crash + Preset/HTTP Gaps | 1 | 6 | 2 | `S2-02`, `S2-07` |
| **Plugins, Installers & Packaging** | `plugins/`, `scripts/install*.py`, `pyproject.toml`, `server.json`, `eos_pkg/` | Skill/Profile/Manifest Drift | 0 | 5 | 3 | `S2-02`, `S2-07` |
| **Totals** | | | **8** | **40** | **15** | |

---

## 2. Ranked Findings (`P0` / `P1` / `P2`)

### 2.1 `P0` Critical Defects (Broken Runtime Paths, Crash Loops, Protocol Mismatches)

1. **`[P0-01]` Infinite `launchd` Respawn Hot-Loop in Email Watcher (`framework/epic.py:18469-18522`, `framework/eos_email_cos.py:1617,1634`)**
   - `render_launchd_plist` creates `dev.epicos.email-watcher` running `epic.py intake watch-email` with `KeepAlive: True` (`eos_email_cos.py:1617,1634`).
   - When `watch-email` runs without `--from-json`, `--from-eml`, `--from-mbox`, or `--stdin`, `epic.py:18505-18521` only prints bridge status and exits `0` immediately — it neither executes `pull_command_argv`, loops, nor invokes `process_owner_email_cos`. `launchd` interprets exit under `KeepAlive: True` as a service that must be immediately restarted, creating a tight respawn loop.
   - **Fix (`S2-07`):** Implement an actual polling/backoff loop (or `StartInterval` + lockfile-guarded single-pass `--once` mode), execute configured `pull_command_argv` safely, and feed ingested messages into `process_owner_email_cos`.

2. **`[P0-02]` Outbound / Owner Email CoS Engine Completely Unwired (`framework/eos_email_cos.py:455,798,1327`)**
   - `draft_outbound_email` (`455`), `send_outbound_email` (`798`), and `process_owner_email_cos` (`1327`) have **zero callers** in `framework/epic.py` and `framework/eos_mcp.py`. Email-to-CoS end-to-end execution is currently library-only dead code for CLI/MCP/daemon users.
   - **Fix (`S2-07`):** Wire CLI subcommands (`eos intake email-cos ...`, `eos mail draft|send`) and MCP tools (`cos`/`full` profiles) + watcher hookup.

3. **`[P0-03]` Missing `framework/eos_service.py` & Cross-Platform Service Layer (`framework/epic.py:14656-14666,18524-18548`, `framework/eos_email_cos.py:1567-1723`)**
   - `framework/eos_service.py` does not exist. Only macOS `launchd` via `eos service install-launchd` exists (`epic.py:14656-14666`, delegating to `eos_email_cos.install_launchd_services`).
   - There is zero Linux `systemd --user` support, zero Windows Task Scheduler / Startup support, and zero `status`/`start`/`stop`/`restart`/`uninstall` lifecycle commands.
   - **Fix (`S2-07`):** Build `framework/eos_service.py` with unified cross-platform abstractions (macOS `launchd` via `launchctl bootstrap gui/<uid>`, Linux `systemd --user`, Windows Task Scheduler / `schtasks`).

4. **`[P0-04]` Cloudflare Email Worker <-> CI Workflow Protocol Mismatch (`examples/integrations/cloudflare-email-to-eos-inbox/worker.js:304` vs `examples/ci/eos-intake.yml:24`)**
   - `worker.js:304` sends GitHub `repository_dispatch` with `event_type: "eos-intake-email"` and `{...intakePayload, hmac_envelope: ...}`.
   - `examples/ci/eos-intake.yml:24` only listens on `types: [eos-intake]` and passes payloads straight to `epic.py new` without verifying `hmac_envelope` or calling `eos intake sync-email`. No `eos-intake-email` CI workflow template exists in `examples/ci/`.
   - **Fix (`S2-02`):** Add `examples/ci/eos-intake-email.yml` listening on `eos-intake-email`, passing `GITHUB_DISPATCH_PAYLOAD` to `eos intake sync-email` with HMAC secret verification (`verify_cloudflare_hmac_envelope`).

5. **`[P0-05]` Cloudflare Email Worker Drops MIME Multiparts & Encodings (`examples/integrations/cloudflare-email-to-eos-inbox/worker.js:154-183,291`)**
   - `extractHeadersAndBody` (`worker.js:154-178`) naively slices raw bytes after `\r\n\r\n` without parsing `multipart/*` boundaries or decoding `base64`/`quoted-printable` `Content-Transfer-Encoding`. Most real email clients send `multipart/alternative` or `base64` payloads, producing garbled raw MIME text in EOS intake.
   - Line `183` fails to strip RFC 5322 display names (`"Name <addr>"`) on `message.to` before `parseRecipientAlias` / `isSupportPublicAddress`.
   - Line `291` interpolates `env.GITHUB_PRIVATE_REPO` directly into a fetch URL without validating `^[^/]+/[^/]+$`.
   - **Fix (`S2-02`):** Implement stdlib/Worker-native MIME part extractor + `base64`/`quoted-printable` decoder, RFC 5322 address normalization, and strict `owner/repo` regex check on `GITHUB_PRIVATE_REPO`.

6. **`[P0-06]` Live GitHub Discussions Sync Polls Non-Existent REST Endpoint (`modules/github_bridge/bridge.py:1671-1676,1696-1703`)**
   - `sync_github_community_inbox` requests `https://api.github.com/repos/{owner}/{repo}/discussions` over REST. GitHub has **no REST endpoint for Discussions** (Discussions are GraphQL-only). Live sync always receives HTTP `404` and silently records Discussions as `skipped: True`.
   - Furthermore, REST pagination (`Link: rel="next"`) is missing even though `max_items` accepts up to `500`.
   - **Fix (`S2-02`):** Query Discussions via GitHub GraphQL API (`repository.discussions`) and implement `Link` header pagination for REST Issues/PRs.

7. **`[P0-07]` `eos_acp.py` `KeyError` Crash on `owner_readonly` and `inbox_only` Modes (`framework/eos_acp.py:71-76,147,167`)**
   - `VALID_ACP_MODES` inherits `eos_mcp.VALID_MCP_PROFILES` (which includes `"owner_readonly"` and `"inbox_only"`), yet `ACP_MODE_RANKS` (`72-76`) only defines `{"readonly": 0, "cos": 1, "full": 2}`.
   - Calling `session/new` or `AcpServer(mode="owner_readonly" | "inbox_only")` immediately raises `KeyError` at line `147`. Additionally, line `167` restricts private opt-in to `("cos", "full")`, excluding `"owner_readonly"`.
   - **Fix (`S2-07`):** Add `"inbox_only": 0` (or explicit isolated rank/denial for readless inbox-only mode) and `"owner_readonly": 0` (or `1` below `cos`) to `ACP_MODE_RANKS`, and allow `"owner_readonly"` private-view opt-in per owner rules.

8. **`[P0-08]` Broken `eos-validate.yml` Path Resolution & Hardcoded Path (`examples/ci/eos-validate.yml:55,64`)**
   - Line `55` uses `p.parent` (`specs/EPIC_001/_eos`) instead of `p.parent.parent` (`specs/EPIC_001`) when passing `--epic` to validation, does not exclude `examples/`, and line `64` hardcodes `eos/epic.py` (fails for PyPI `eos` or global `~/.eos/bin/eos` installs).
   - **Fix (`S2-02`):** Resolve epic root via `p.parent.parent`, exclude `examples/` by default, and prefer `eos` / `python3 eos/epic.py` fallback.

---

### 2.2 `P1` High-Severity Gaps (Missing Integrations, API Fidelity Drift, Silent Failures)

#### A. Trackers & Observability (`modules/trackers/`)
9. **`[P1-01]` HubSpot Missing from `SUPPORTED_PROVIDERS` (`modules/trackers/bridge.py:61-69`):** `SUPPORTED_PROVIDERS` covers `jira`, `linear`, `trello`, `notion`, `salesforce`, `generic`, `sentry`, `datadog`, `ci-log` — **HubSpot (`tickets` / `deals` / `associations`) is absent** despite audit scope expectations (`S2-02`).
10. **`[P1-02]` Jira ADF & Pagination Loss (`modules/trackers/bridge.py:517-579,655-698,947-954`):** `_extract_adf_text` drops `marks` (losing hyperlink URLs) and drops `codeBlock` newlines/language tags; Jira fetch ignores `nextPageToken`/`isLast` (Enhanced Search `/search/jql`) and `startAt`/`total`; `Incident` issue type is not mapped/tagged as `bug`.
11. **`[P1-03]` Linear Pagination & Standard Webhook Payload Failure (`modules/trackers/bridge.py:700-733,954-968`):** GraphQL fetch ignores `pageInfo` (`hasNextPage`/`endCursor`); `_extract_raw_items` only handles `data.issues.nodes` and fails on standard Linear Issue webhook envelopes `{type: "Issue", data: {id, identifier, title, ...}}`.
12. **`[P1-04]` Notion Pagination & PII Leakage Risk (`modules/trackers/bridge.py:767-838`):** Ignores `has_more`/`next_cursor`; **PII guardrail gap**: `email` and `phone_number` Notion database property types are skipped and omitted from `extra_pii_text` fed to `scan_text_for_pii`.
13. **`[P1-05]` Salesforce Pagination & Missing Standard PII Fields (`modules/trackers/bridge.py:841-901`):** Ignores `done`/`nextRecordsUrl` SOQL pagination; misses `BillingStreet`, `ShippingStreet`, `OtherStreet`, `PersonEmail`, `PersonMobilePhone` during PII redaction.
14. **`[P1-06]` Datadog Comma-Separated Tags & Sentry Event API Entries (`modules/trackers/observability.py:375,451-515,593`):**
    - Datadog `_extract_label_names` returns `[]` when `tags` is a comma-separated string (standard format in Datadog Monitor webhooks and Events v1).
    - Sentry parser ignores Sentry Event API `entries: [{type: "exception", ...}]`, misses `sntryo_` org auth tokens in secret scrubbing, and does not scrub IPv6 addresses.
15. **`[P1-07]` `export_status` Only Emits Markdown/JSON (`modules/trackers/bridge.py:1624-1747`):** No native Jira ADF comment document builder or Linear GraphQL `commentCreate` payload formatter.

#### B. GitHub Bridge, Actions & CI Templates (`modules/github_bridge/`, `actions/`, `examples/ci/`, `examples/integrations/`)
16. **`[P1-08]` GitHub Discussion Reply Requires Raw GraphQL Node ID (`modules/github_bridge/bridge.py:2049-2063`):** `send_github_community_reply` forwards `target_ref` raw as `$discussionId: ID!` without resolving `#number` or discussion URLs to GraphQL node IDs.
17. **`[P1-09]` Autopilot PR Creation Missing & CLI Parser Split (`modules/github_bridge/bridge.py:981,2164-2303`, `hooks.py:78-110`):** `build_autopilot_pr_payload` builds JSON only (no live `create_autopilot_draft_pr` via `eos_remote_transport`); `hooks.py` monkeypatches `--require-signed-commits` onto `bridge.py`'s parser instead of declaring it natively in `bridge.py`.
18. **`[P1-10]` `eos-pr-proof-fork-comment.yml` Missing Fork Guard & Pagination (`examples/ci/eos-pr-proof-fork-comment.yml:21`):** Omits `github.event.workflow_run.head_repository.fork == true`, causing redundant runs on same-repo PRs; `/artifacts` and `/comments` do not paginate.
19. **`[P1-11]` Bare `git push` Races in CI Intake/Bridge Workflows (`examples/ci/{eos-ci-bug-intake.yml:210,eos-github-bridge.yml:169,eos-intake.yml:287}`):** Workflows execute bare `git push` without `git pull --rebase` retry loops, causing spurious failures on concurrent merges.
20. **`[P1-12]` `actions/eos-proof-check/action.yml` Gaps:** Missing `require-signed-commits` input (supported by `eos_proof` / `github_bridge`), unpaginated `/comments?per_page=100`, and bot comment lookup hardcoded to `github-actions[bot]`.
21. **`[P1-13]` Integration Recipe Security & Drift (`examples/integrations/jira-jql-eos-sync.yml:46,51`, `hermes-plugin-catalog-eos.yaml:6`, `n8n-eos-linear-sync.json:19,155`):**
    - `jira-jql-eos-sync.yml` uses unpinned `@v4`/`@v5` actions (violates 40-char SHA pinning rules checked by EOS invariants).
    - `hermes-plugin-catalog-eos.yaml:6` retains stale `<PINNED_40_CHAR_V1_3_1_SHA>` placeholder.
    - `n8n-eos-linear-sync.json:19,155` dumps raw Jira ADF JSON string into description and omits `tracker_issue_id` regex validation.

#### C. Webhooks & FinOps Parsers (`framework/eos_webhooks.py`, `framework/eos_finops_parsers.py`)
22. **`[P1-14]` Webhook DNS-Rebinding TOCTOU (`framework/eos_webhooks.py:535,1005`):** `validate_webhook_url` resolves DNS prior to `active_opener.open`, leaving a TOCTOU window where an attacker DNS entry can switch from public IP to RFC1918/loopback before `urlopen` connects.
23. **`[P1-15]` Webhook Missing `secret_env` Silently Sends Unsigned (`framework/eos_webhooks.py:966`) & Slack Block Limits (`726`):** If a target specifies `secret_env` whose env var is unset, delivery silently downgrades to unsigned instead of failing loudly; Slack `mrkdwn` text is not HTML-escaped (`&`, `<`, `>`) or truncated to Slack's 3,000-character section block limit.
24. **`[P1-16]` Codex FinOps Double-Counting Risk (`framework/eos_finops_parsers.py:1038,1225`):** `total_token_usage` fallback (`1038`) risks cumulative double-counting across streamed events, and line `1225` adds `eff_cached` onto `eff_in` even though OpenAI `input_tokens` already includes `cached_tokens`!
25. **`[P1-17]` OTLP Receiver Missing Gzip, Chunked Bodies & `gen_ai.provider.name` (`framework/eos_finops_parsers.py:2623-2678`):** Rejects/corrupts `Content-Encoding: gzip` OTLP/HTTP payloads (default in OpenTelemetry SDKs), lacks `Transfer-Encoding: chunked` reading, and omits newer OTel GenAI `gen_ai.provider.name` attribute.
26. **`[P1-18]` OpenCode SQLite Cursor & Devin Parser Absence (`framework/eos_finops_parsers.py:2822-2835,3059`):** OpenCode SQLite parser lacks incremental rowid cursor (re-scans whole DB) and JSON `data` column parsing; Cognition Devin has no session/API FinOps parser (`devin-eos-integration.md` still relies on manual `--acus`).

#### D. Email-to-CoS & Service Execution (`framework/eos_email_cos.py`, `framework/eos_intake.py`)
27. **`[P1-19]` Broken LaunchAgent Binary Path & Minimal `PATH` (`framework/eos_email_cos.py:1609-1611,1638,1713`):**
    - `render_launchd_plist` resolves `root / "framework" / "epic.py"` or `root / "eos" / "epic.py"`, which fails for PyPI wheel (`EOS_PACKAGE_INSTALL=1`) installs lacking repo-local `eos/epic.py`.
    - Line `1638` hardcodes `PATH=/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin`, stripping Conda/venv/pyenv binaries (such as `pull_command_argv` CLIs).
    - Line `1713` calls deprecated `launchctl load -w` instead of `launchctl bootstrap gui/$(id -u)` + `launchctl enable`/`kickstart`.
28. **`[P1-20]` Cloudflare Email Sending Endpoint & Gmail Auth/Header Bugs (`framework/eos_email_cos.py:702,735,752`):**
    - Line `702` hits `https://api.cloudflare.com/client/v4/email/sending` without account scoping or Email Routing Worker binding semantics.
    - Line `735` emits raw `Subject` without RFC-2047 encoding for non-ASCII characters in Gmail API RFC 2822 payloads.
    - Line `752` only accepts short-lived `GMAIL_ACCESS_TOKEN` with no OAuth2 refresh-token exchange (`refresh_token` + `client_id` + `client_secret`) for unattended CoS daemon operation.
29. **`[P1-21]` Missing Turnstile Channel & Worker Reference (`framework/eos_intake.py:113`, `examples/integrations/`):** `VALID_INTAKE_CHANNELS` lacks `"web_turnstile"` / `"web_contact"`, and `examples/integrations/` has no Cloudflare Turnstile Worker + CI intake template for `S2-05`.

#### E. LLM Providers (`framework/eos_chat_store.py`, `framework/eos_control.py`)
30. **`[P1-22]` Missing `S2-02` Provider Presets & Env Override (`framework/eos_chat_store.py:46-135,326-346`):** `PROVIDER_CATALOG` has 8 providers and lacks first-class `deepseek`, `xai`, `groq`, and `mistral` presets; `load_settings` (`326-343`) lacks `EOS_CHAT_API_KEY_ENV` override and silently swallows exceptions at line `346`.
31. **`[P1-23]` Cloudflare Bot Fight Mode `403 (1010)` Across All HTTP Providers (`framework/eos_control.py:5378-5494`):** `_call_openai_compat_provider`, `_call_anthropic_provider`, and `_call_gemini_provider` send no `User-Agent` header. Python `urllib`'s default `Python-urllib/3.x` is rejected with `403 error code: 1010` by Groq, xAI, and Mistral behind Cloudflare.
32. **`[P1-24]` Gemini Thinking Token Starvation (`MAX_TOKENS`) & Unquoted Model URL (`framework/eos_control.py:5487,5492,5505`):**
    - `maxOutputTokens: 4096` shares its budget with Gemini 2.5+ thinking tokens, causing truncated JSON/replies with `finishReason=MAX_TOKENS`.
    - `model` is interpolated into the Gemini URL without `urllib.parse.quote`.
33. **`[P1-25]` OpenAI Reasoning Model Incompatibilities & Opaque `HTTPError`s (`framework/eos_control.py:5396,5445,5498`):**
    - Reasoning models (`o1`, `o3`, `o4`, `gpt-5`) reject `temperature: 0.2` and `max_tokens` (require `max_completion_tokens` / omitted temperature).
    - `HTTPError` response bodies are never read/parsed before raising at lines `5396, 5445, 5498`, hiding upstream rate-limit/model-error details; `timeout=25` is too tight for reasoning/local LLMs.
34. **`[P1-26]` History Role Alternation Violation (`framework/eos_control.py:5316-5335`):** `_prepare_history_turns` does not merge consecutive same-role messages or enforce alternating `user`/`assistant` turns required by Anthropic Messages API and Gemini `generateContent`.

#### F. MCP, HTTP Transport, ACP & Client Presets (`framework/eos_mcp*.py`, `framework/eos_acp.py`, `framework/eos_clients.py`)
35. **`[P1-27]` Missing `codex` Preset in `MCP_CLIENT_SPECS` & Wheel Entrypoint Fallback (`framework/eos_mcp.py:220-364,8303-8309`):**
    - `eos_clients.py:70-79` and `install_plugin.py:340-354` support `codex` (`.codex/config.toml`), yet `MCP_CLIENT_SPECS` in `eos_mcp.py` omits `codex`, so `eos mcp config --client codex` fails!
    - `eos_mcp.py:8303-8309` falls back to `python3 <site-packages>/epic.py` instead of `eos-mcp` or `sys.executable` when packaged via PyPI wheel, and `goose` (`config_format="yaml"`) returns JSON rather than YAML.
36. **`[P1-28]` `resources/read` Forces `exclude_private=True` Under `owner_readonly` (`framework/eos_mcp.py:7853`):** `exclude_private_req = False if raw_ex is False else True` hides private notes/cards on all 8 `eos://` resources even under `owner_readonly` because standard MCP `resources/read` clients only send `{uri}`.
37. **`[P1-29]` Streamable-HTTP MCP Gaps (`framework/eos_mcp_http.py:694-757,1073,1314-1336`, `framework/eos_mcp.py:371`):**
    - Stale dead `owner_readonly` compat shim at lines `694-757`.
    - Rejects `Transfer-Encoding: chunked` (`411`, line `1332`) and JSON-RPC batch arrays (`400`, line `1073`).
    - Returns `405` on `GET /mcp` and omits `Mcp-Session-Id` header + `2025-06-18` MCP protocol version negotiation (`eos_mcp.py:371`).
38. **`[P1-30]` Missing MCP Tools for `S2-07` Capabilities (`framework/eos_mcp.py`, `server.json`):** Zero MCP tools exist for `eos_email_cos` (`draft`/`send`/`process`) or card archive/trash/restore (`eos_card_lifecycle`), which `S2-07` requires under `cos`/`full` (and inspection under `owner_readonly`).

#### G. Plugins, Installers & Packaging (`plugins/`, `scripts/install*.py`, `pyproject.toml`, `eos_pkg/`)
39. **`[P1-31]` `plugins/hermes-eos/__init__.py:15` Profile Desync & Unimportable README Snippet (`plugins/hermes-eos/README.md:27`):**
    - `VALID_PROFILES` in `plugins/hermes-eos/__init__.py:15` omits `"inbox_only"`, desynchronized from `plugins/hermes-eos/plugin.yaml:26`.
    - `plugins/hermes-eos/README.md:27` documents `from plugins.hermes_eos import ...` while the directory is named `plugins/hermes-eos` (hyphenated, non-importable in Python).
40. **`[P1-32]` Plugin Skill & Slash-Command Matrix Drift (`plugins/`, `scripts/install_plugin.py:308-371`):**
    - `plugins/claude-eos/commands/` has 14 `.md` files (`eos.md`..`eos-top.md`); `plugins/claude-eos/skills/` has only `eos-workflow`; `plugins/antigravity-eos/skills/` and `plugins/agent-plugin/skills/` each have 15 skills (14 + `eos-workflow`, missing a `/eos-workflow.md` mirror in `claude-eos/commands/`).
    - `scripts/install_plugin.py:308-371` installs only `eos-workflow` + `eos-govern` into `skills/` for `claude`, `cursor`, `codex`, `opencode`, `cline`, `roo`, `zed`, `goose`, `amp` — omitting the other 13 `eos*` skill directories and omitting `commands/` for `codex` and wave-2 clients.
    - `plugins/agent-plugin/README.md:37` claims it only contains `skills/eos-workflow/SKILL.md` (stale relative to the 15 bundled skills).
41. **`[P1-33]` `REQUIRED_PACKAGED_RUNTIME_ASSETS` Incomplete (`scripts/install.py:106-150`) & `pyproject.toml` Windows Classifier Missing (`pyproject.toml:30-31`):**
    - `REQUIRED_PACKAGED_RUNTIME_ASSETS` (`install.py:106-150`) omits active runtime modules in `framework/`: `eos_webhooks.py`, `eos_control.py`, `eos_chat_store.py`, `eos_mcp.py`, `eos_version.py`, `eos_site.py`, `eos_blueprints.py`, `eos_community.py`, `eos_orchestrator.py`, `eos_rules_lint.py`, `eos_sentinel.py`, `eos_showcase.py`, `audit_state.py`, `claim_store.py`, `knowledge.py`, `paper_trail.py`, `streams.py` (and will need `eos_service.py` in `S2-07`).
    - `pyproject.toml:30-31` does not declare Microsoft Windows OS trove classifier ahead of `S2-07` cross-platform service support.

---

### 2.3 `P2` Polish, Ergonomics & Hardening Gaps

1. **`[P2-01]` Trackers CLI/Docs Parity (`modules/trackers/`):** Add `TRACKERS_RULES.md` examples for HubSpot and webhook signatures, plus `--dry-run` payload inspection on `export_status`.
2. **`[P2-02]` Trackers `generic` JSON Mapping Validation (`modules/trackers/bridge.py`):** Emit field-level error context instead of silent skipping when a configured JSONPath/key is missing.
3. **`[P2-03]` GitHub Bridge Rate-Limit Headers (`modules/github_bridge/bridge.py`):** Expose `X-RateLimit-Remaining` / `Retry-After` telemetry cleanly in sync summaries.
4. **`[P2-04]` CI Workflow Template Deduplication (`examples/ci/README.md`):** Update `examples/ci/README.md` index once `eos-intake-email.yml` and `eos-intake-turnstile.yml` are added.
5. **`[P2-05]` Webhook User-Agent Version Sync (`framework/eos_webhooks.py:986`):** Replace hardcoded `EOS-Webhooks/1.2.0` with `f"EOS-Webhooks/{EOS_VERSION}"`.
6. **`[P2-06]` FinOps Parser Unit Parity (`framework/eos_finops_parsers.py`):** Add explicit schema version tags to parsed OTLP/OpenCode/Codex records for audit replay.
7. **`[P2-07]` Intake Header Sanitization (`framework/eos_intake.py`):** Standardize attachment metadata logging and bounced-address classification across Cloudflare and Gmail pull bridges.
8. **`[P2-08]` Email CoS Rich Dry-Run Preview (`framework/eos_email_cos.py`):** Include decoded MIME preview, recipient policy tier, and thread linkage in JSON dry-run output.
9. **`[P2-09]` Chat Store Provider Model Catalog Freshness (`framework/eos_chat_store.py:46-135`):** Surface `api_key_env`, `default_model`, `supports_reasoning`, and `supports_streaming` uniformly in catalog metadata.
10. **`[P2-10]` LLM Provider Timeout Config (`framework/eos_control.py`):** Allow configurable per-provider timeout (default `>=60s` for reasoning/local models instead of fixed `25s`).
11. **`[P2-11]` MCP Client Config Output Parity (`framework/eos_mcp.py`):** Emit real YAML for `goose` (`config_format="yaml"`) instead of JSON fallback.
12. **`[P2-12]` MCP Init/Clients Diagnostic Hint (`framework/eos_clients.py`, `framework/eos_init.py`):** Align preset count assertions across `eos_clients.py` (16 with `codex`), `eos_mcp.py`, and `install_plugin.py`.
13. **`[P2-13]` Plugin Hook Diagnostics (`plugins/antigravity-eos/hooks/eos_board_poll.py`):** Document latency budget and `--json` self-test flag cleanly in `plugins/antigravity-eos/README.md`.
14. **`[P2-14]` Wheel Smoke Verification (`eos_pkg/__init__.py`, `pyproject.toml`):** Add CI wheel install + `eos` / `eos-mcp` entry-point smoke test on Linux, macOS, and Windows runners.
15. **`[P2-15]` `server.json` Profile Metadata Sync (`server.json`):** Keep tool counts and remote/Streamable-HTTP transport capabilities synchronized once `S2-07` adds Email-CoS & Archive-Trash tools.

---

## 3. Concrete Flesh-Out & Contract-Test Plan

### 3.1 `S2-02` — Trackers, GitHub Bridge, CI, Webhooks, FinOps, LLM Providers & Packaging

#### Flesh-Out Changes
1. **`modules/trackers/bridge.py` & `observability.py`:**
   - Add `hubspot` provider (`tickets` / `deals` REST v3 payload normalizer + PII scan on `email`, `phone`, `hs_ticket_subject`, `content`).
   - Jira: preserve ADF hyperlink `marks` (`[text](href)`), `codeBlock` fenced formatting/newlines, `/search/jql` `nextPageToken`/`isLast` pagination, and map `Incident` -> `bug`.
   - Linear: add GraphQL `pageInfo` pagination and support single-issue webhook payload `{type: "Issue", data: {...}}`.
   - Notion: add `has_more`/`next_cursor` pagination; include `email` and `phone_number` property values in `extra_pii_text`.
   - Salesforce: add `done`/`nextRecordsUrl` pagination and scrub `BillingStreet`/`ShippingStreet`/`OtherStreet`/`PersonEmail`/`PersonMobilePhone`.
   - `export_status`: support `--format markdown|json|jira-adf|linear-graphql`.
   - Datadog/Sentry: parse comma-separated Datadog `tags` strings; extract Sentry `entries[].data.values` exception stacktraces; scrub `sntryo_` tokens and IPv6 addresses.
2. **`modules/github_bridge/bridge.py` & `hooks.py`:**
   - Replace broken `/repos/{o}/{r}/discussions` REST call with GraphQL `repository.discussions` query; implement `Link` header pagination across Issues/PRs.
   - Resolve `#number` or discussion URL to GraphQL node ID before calling `addDiscussionComment`.
   - Add `create_autopilot_draft_pr` via `eos_remote_transport` and move `--require-signed-commits` directly into `bridge.py`'s CLI parser.
3. **CI Workflows & Integrations (`actions/eos-proof-check/action.yml`, `examples/ci/`, `examples/integrations/`):**
   - Fix `examples/ci/eos-validate.yml` (`p.parent.parent`, exclude `examples/`, `eos` CLI fallback).
   - Add `examples/ci/eos-intake-email.yml` matching `worker.js`'s `eos-intake-email` dispatch with `hmac_envelope` verification; upgrade `worker.js` with `multipart/*` + `base64`/`quoted-printable` decoding, RFC 5322 `to` address parsing, and `GITHUB_PRIVATE_REPO` regex check.
   - Add fork check to `eos-pr-proof-fork-comment.yml` + pagination; add `git pull --rebase` retry to intake/bridge workflows; add `require-signed-commits` input + pagination to `actions/eos-proof-check/action.yml`.
   - Pin actions in `examples/integrations/jira-jql-eos-sync.yml` to 40-char SHAs; replace `<PINNED_40_CHAR_V1_3_1_SHA>` in `hermes-plugin-catalog-eos.yaml`; fix `n8n-eos-linear-sync.json` ADF flattening & `tracker_issue_id` validation.
4. **`framework/eos_webhooks.py` & `framework/eos_finops_parsers.py`:**
   - Pin resolved IP during HTTP connection in `eos_webhooks.py` (prevent DNS-rebinding TOCTOU); fail closed if `secret_env` is configured but missing; escape `&<>` and enforce 3,000-char limit in Slack blocks; use `EOS_VERSION` in `User-Agent`.
   - Fix Codex `cached_tokens` double-counting (`eos_finops_parsers.py:1225`) and `total_token_usage` streaming guard (`1038`); add gzip + chunked decoding and `gen_ai.provider.name` in OTLP receiver; add incremental rowid cursor + `data` JSON parsing for OpenCode SQLite; add Devin API/export JSON parser.
5. **`framework/eos_chat_store.py` & `framework/eos_control.py`:**
   - Add `deepseek`, `xai`, `groq`, and `mistral` presets to `PROVIDER_CATALOG` + `EOS_CHAT_API_KEY_ENV` override + explicit error logging (`load_settings`).
   - Add explicit `User-Agent` header (`EOS/<version>`) to all provider HTTP calls (`403 1010` Cloudflare fix).
   - Fix Gemini `maxOutputTokens` budget/thinking headroom + `urllib.parse.quote(model)` + `HTTPError` body extraction + alternating role normalizer + OpenAI reasoning parameter handling (`max_completion_tokens`, omit `temperature`).
6. **`framework/eos_mcp.py`, `plugins/`, `scripts/install*.py`:**
   - Add `codex` to `MCP_CLIENT_SPECS`, emit true YAML for `goose`, fix PyPI wheel `eos-mcp` binary resolution (`eos_mcp.py:8303-8309`).
   - Sync `plugins/hermes-eos/__init__.py` (`inbox_only`), fix `hermes-eos/README.md` import snippet, reconcile `/eos*` skill/command bundles in `install_plugin.py`, and complete `REQUIRED_PACKAGED_RUNTIME_ASSETS` in `scripts/install.py`.

#### Contract Tests (`S2-02`)
- Fake HTTP/GraphQL fixture suites (zero network) for: Jira ADF marks+pagination, Linear webhook+pagination, HubSpot tickets/PII, Notion email/phone PII+pagination, Salesforce address/phone PII+pagination, Datadog comma tags, Sentry event `entries` + `sntryo_` + IPv6.
- GitHub GraphQL Discussions sync + `#number` -> node ID reply resolution + `Link` header pagination tests.
- Cloudflare `worker.js` MIME/encoding parser fixture tests (Node/Deno/stdlib harness or structural validator + Python `eos_intake` E2E test with `eos-intake-email` dispatch fixture).
- `eos_webhooks` DNS-rebinding negative test, missing `secret_env` fail-closed test, Slack block escaping/3000-char truncation test.
- `eos_finops_parsers` Codex non-double-counting cached token test, gzipped OTLP test, OpenCode cursor test, Devin parser test.
- `eos_control` / `eos_chat_store` preset tests for DeepSeek/xAI/Groq/Mistral checking `User-Agent` header presence, role alternation, Gemini URL quoting + `HTTPError` detail propagation, and OpenAI reasoning payload shaping.

---

### 3.2 `S2-05` — Cloudflare Turnstile Web Contact Form -> `eos_intake` Bridge

#### Readiness Assessment & Gap Plan
- **Current state:** `framework/eos_intake.py` already provides `verify_cloudflare_hmac_envelope` for the Email Worker, and `examples/integrations/cloudflare-email-to-eos-inbox/` shows the edge-verify -> `repository_dispatch` pattern. However, `VALID_INTAKE_CHANNELS` (`framework/eos_intake.py:113`) lacks a `"web_turnstile"` / `"web_contact"` channel, and no Turnstile Worker + CI intake workflow exists.
- **Concrete Flesh-Out:**
  1. Add `"web_turnstile"` to `VALID_INTAKE_CHANNELS` in `framework/eos_intake.py`, with dedicated sanitization (`strip_html`, attachment-free length caps, replay-safe `nonce`/`ts` HMAC check reusing `verify_cloudflare_hmac_envelope`, and optional `turnstile_score`/`action` metadata stored as quarantined intake provenance).
  2. Add `examples/integrations/cloudflare-turnstile-contact/` (`worker.js`, `wrangler.toml.example`, `contact-form.html`, `README.md`):
     - Edge CORS + origin allowlist + per-IP rate limiting + payload size limit.
     - Server-side POST to `https://challenges.cloudflare.com/turnstile/v0/siteverify` with `TURNSTILE_SECRET_KEY`, `cf-turnstile-response`, and `CF-Connecting-IP`; reject `success !== true` (`403`).
     - Sign validated JSON contact payload with HMAC-SHA256 (`ts`, `nonce`, `body_sha256`) and dispatch `repository_dispatch` (`event_type: "eos-intake-web"`) or enqueue to private intake queue.
  3. Add `examples/ci/eos-intake-web.yml` listening on `types: [eos-intake-web]` (SHA-pinned actions, `verify_cloudflare_hmac_envelope`, routing to `eos intake add --channel web_turnstile --quarantine`).

#### Contract Tests (`S2-05`)
- Positive/negative/replay HMAC envelope tests for `web_turnstile` in `tests/test_eos_intake.py`.
- Prompt-injection / HTML / oversized body / spoofed field tests verifying strict `<untrusted_intake>` quarantine.
- Structural/JS static audit in `tests/` asserting `siteverify` server-side call, `TURNSTILE_SECRET_KEY` env usage, origin check, and matching CI workflow dispatch `event_type`.

---

### 3.3 `S2-07` — `owner_readonly` Streamable-HTTP MCP, Archive-Trash, Email-to-CoS & Cross-Platform `eos service`

#### Readiness Assessment & Gap Plan
1. **`owner_readonly` Streamable-HTTP MCP & ACP (`framework/eos_mcp.py`, `framework/eos_mcp_http.py`, `framework/eos_acp.py`, `server.json`):**
   - Fix `ACP_MODE_RANKS` (`eos_acp.py:72-76`) to support `"owner_readonly"` and `"inbox_only"` without `KeyError`, and allow `"owner_readonly"` private opt-in (`line 167`).
   - Update `resources/read` (`eos_mcp.py:7853`) so `owner_readonly` (when explicitly authorized by owner session/token) can read `eos://` resources without forced `exclude_private=True` truncation when client omits custom params.
   - Clean out stale dead `owner_readonly` compat shim in `eos_mcp_http.py:694-757`, support `Transfer-Encoding: chunked`, JSON-RPC batch arrays, `Mcp-Session-Id` header, `2025-06-18` protocol version negotiation, and explicit SSE/`GET /mcp` behavior per MCP Streamable-HTTP spec.
2. **Archive-Trash & Email-to-CoS MCP/CLI Exposure (`framework/eos_mcp.py`, `framework/eos_email_cos.py`, `framework/epic.py`, `server.json`):**
   - Expose `eos_card_lifecycle` archive/trash/restore tools and `eos_email_cos` draft/send/process tools in `eos_mcp.py` (`cos`/`full` for mutations; read-only inspection in `readonly`/`owner_readonly` if non-secret) and synchronize `server.json` tool counts/capabilities.
   - Fix `eos_email_cos.py:702` Cloudflare Email Routing endpoint/account scoping, `735` RFC-2047 subject encoding, and `752` Gmail OAuth2 refresh-token support.
   - Wire `process_owner_email_cos`, `draft_outbound_email`, and `send_outbound_email` into `epic.py` CLI subcommands.
3. **Cross-Platform `framework/eos_service.py` (macOS / Linux / Windows) & Watcher Fix:**
   - Create `framework/eos_service.py` implementing uniform `install`, `uninstall`, `start`, `stop`, `restart`, `status`, and `logs` across:
     - **macOS (`launchd`):** `launchctl bootstrap gui/<uid>` + `enable` + `kickstart` (replacing deprecated `launchctl load -w`), resolving Wheel entrypoint (`eos` / `sys.executable -m eos_pkg`) rather than hardcoded repo `epic.py`, and preserving active virtualenv/Conda `PATH` safely.
     - **Linux (`systemd --user`):** Generate `~/.config/systemd/user/epicos-*.service` (and optional `.timer` / `Restart=on-failure`, `RestartSec=5`) + `systemctl --user daemon-reload && systemctl --user enable --now ...`.
     - **Windows (Task Scheduler / Startup):** Generate Task Scheduler XML (`schtasks /Create /TN ... /XML ...` or non-admin logon/minute trigger) cleanly without shell-quoting pitfalls.
   - Fix `epic.py:18469-18522` (`intake watch-email`): implement single-pass (`--once`) vs interval loop (`--interval <sec>` with backoff + PID/lockfile), invoke configured `pull_command_argv`, and dispatch owner emails to `process_owner_email_cos` so `KeepAlive`/`Restart` never enters a 0-second hot loop.
   - Register `eos_service.py` in `scripts/install.py` (`REQUIRED_PACKAGED_RUNTIME_ASSETS`) and add Windows OS classifier to `pyproject.toml`.

#### Contract Tests (`S2-07`)
- `test_acp_v170.py`: regression tests for `AcpServer(mode="owner_readonly")` and `AcpServer(mode="inbox_only")` (no `KeyError`, exact capability matrix checks).
- `test_mcp_http_v190.py`: Streamable-HTTP tests for `owner_readonly` read/resource parity, `Mcp-Session-Id`, chunked request body, JSON-RPC batch arrays, and protocol version `2025-06-18`.
- `test_card_lifecycle_and_email_cos_v190.py`: E2E CLI + MCP tests for archive/trash/restore + `draft_outbound_email`/`send_outbound_email`/`process_owner_email_cos`, RFC-2047 subjects, Gmail refresh-token exchange (mocked HTTP), and `watch-email` single-pass + loop-exit contract.
- New `tests/test_eos_service_cross_platform.py`: dry-run/render/lifecycle unit tests (mocked `subprocess.run`) for macOS `launchd` (`bootstrap`/`bootout`), Linux `systemd --user` unit generation, Windows Task Scheduler XML/command generation, wheel entrypoint resolution (`EOS_PACKAGE_INSTALL=1`), and zero-hot-loop validation.

---

## 4. Existing vs. Missing Contract-Test Inventory

| Surface | Existing Tests Found (`tests/`) | Critical Missing Contract Coverage |
| :--- | :--- | :--- |
| **Trackers & Observability** | `test_trackers_bridge_v130.py`, `test_eco_observability_intake.py` | HubSpot provider; Jira ADF marks/pagination/`Incident`; Linear webhook & `pageInfo`; Notion `email`/`phone_number` PII & pagination; Salesforce address/phone PII & `nextRecordsUrl`; Datadog string `tags`; Sentry `entries` + `sntryo_` + IPv6; `export_status` ADF/GraphQL |
| **GitHub Bridge & CI** | `test_github_bridge_and_intake_v120.py`, `test_github_bridge_v190.py`, `test_pr_proof_action_workflows.py`, `test_ci_sha_pinning_v160.py`, `test_signed_commits_proof.py`, `test_autopilot_v2_v190.py` | Live GraphQL Discussions sync + `#num` node-ID reply resolution + `Link` pagination; `eos-validate.yml` `--epic` depth check; `eos-intake-email.yml` E2E dispatch; `actions/eos-proof-check` `require-signed-commits` + pagination |
| **Webhooks & FinOps** | `test_webhooks_v120.py`, `test_finops_parsers.py`, `test_finops_otlp_v160.py`, `test_devin_integration_v140.py` | Webhook DNS-rebinding pin, fail-closed `secret_env`, Slack escaping/truncation; Codex `cached_tokens` non-double-counting; OTLP gzip/chunked/`gen_ai.provider.name`; OpenCode rowid cursor; Devin API parser |
| **Intake & Turnstile** | `test_eos_intake.py`, `test_inb008_two_tier_intake_v190.py` | Cloudflare `worker.js` MIME multipart + `base64`/`quoted-printable` + display-name parsing; `web_turnstile` channel + `siteverify` Worker contract |
| **Email-CoS & Service** | `test_card_lifecycle_and_email_cos_v190.py` | `watch-email` loop vs hot-exit regression; CLI/MCP wiring for `process_owner_email_cos`/draft/send; Gmail refresh token & RFC-2047 subject; `eos_service.py` macOS/Linux/Windows cross-platform render/control tests |
| **LLM Chat Providers** | `test_control_plane_and_chat.py`, `test_rolling_chat_and_settings.py`, `test_eos_assistant.py` | DeepSeek/xAI/Groq/Mistral presets; `User-Agent` anti-Cloudflare-1010 header check; Gemini thinking-token `MAX_TOKENS` & model URL quoting; OpenAI reasoning params; `HTTPError` body propagation; role alternation |
| **MCP, HTTP & ACP** | `test_eos_mcp.py`, `test_mcp_v190.py`, `test_mcp_http_v190.py`, `test_eco_mcp_presets_and_resources.py`, `test_acp_v170.py`, `test_mcp_doctor_v150.py` | `codex` preset in `MCP_CLIENT_SPECS`; YAML output for `goose`; `resources/read` under `owner_readonly`; HTTP chunked/batch/`Mcp-Session-Id`/`2025-06-18`; `AcpServer` on `owner_readonly` & `inbox_only`; Archive-Trash & Email-CoS MCP tools |
| **Plugins & Packaging** | `test_ide_plugins_v120.py`, `test_eco_plugins_and_sandbox.py`, `test_wave2_clients_and_trust_v160.py`, `test_installation.py`, `test_upgrade_safety.py`, `test_v190_config_factory_manifest.py` | `hermes-eos` `VALID_PROFILES` parity (`inbox_only`) + valid Python import doc; `install_plugin.py` full 14/15 skill & command matrix; `REQUIRED_PACKAGED_RUNTIME_ASSETS` completeness audit; Windows wheel install smoke test |
