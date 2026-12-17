---
id: 052_000_P25
epic: EPIC_052_P25
title: "SwarmCNS v2.5.1 Master Orchestration: OpenCode Hooks, FinOps Cache Hit % & Auto-Attribution, Auto-Import & Dashboard Service"
status: active
target_version: "2.5.1"
created: "2026-12-17"
work_sections:
  - "§1"
  - "§2"
  - "§3"
  - "§4"
  - "§5"
---

# 052_000_P25 — SwarmCNS v2.5.1 Master Orchestration

SwarmCNS `v2.5.1` builds on verified local hardening commit `539abe8` (`main`) and ships four focused developer-experience and FinOps upgrades with full formal/AST/i18n verification and Release Playbook Gates 0–6.

## §1 — Native OpenCode TypeScript Lifecycle Hooks & Supply-Chain Audit (`S1-01`)
<!-- eos:work S1-01 -->

- Ship a zero-dependency TypeScript OpenCode plugin bundle at `plugins/opencode-swarmcns/cns.ts` (using only Node/Bun built-ins: `node:fs`, `node:path`) exporting a standard OpenCode plugin factory + default export:
  - **`tool.execute.before`**: Card-guard blocking raw file creation/overwrite tools AND mutating shell writes (`>`, `>>`, `>|`, `&>`, `tee`, `sed -i`, `rm`, `dd of=`, `python -c ... open(...)`, etc.) targeting `_cns/EPIC.md`, `_cns/work/<ID>.md`, `_eos/EPIC.md`, or `_eos/work/<ID>.md` (path-normalized, allowing targeted edits to existing compliant cards per `D-20261217-01`, legitimate `cns` / `epic.py` CLI invocations, and all non-card paths), throwing an actionable error pointing to `cns new`/`cns bug`/`cns card`/`cns claim`/`cns release`.
  - **`experimental.chat.system.transform`** (and observe-only `session.created` state bootstrap): Live `.cns-board/` (and legacy `.eos-board/`) unread directive & open follow-on radar injection, bounded file reads, graceful fail-open on non-CNS repos (`<20ms`, zero crashes).
- Wire `scripts/install_plugin.py --target opencode` to install `plugins/cns.ts` non-destructively into `<prefix>/plugins/cns.ts` (default `~/.config/opencode/plugins/cns.ts`, or repo-local `.opencode/plugins/cns.ts` when `--prefix .opencode` is passed), alongside existing OpenCode MCP snippet, skills, slash commands, and `.cns-plugin.json` stamp.
- Extend `framework/cns_trust.py` (`verify-repo`) to statically audit `.opencode/plugins/` (and `.opencode/plugin/`) for supply-chain safety (flagging untrusted/suspicious network/exec/exfil hooks while recognizing clean bundled `cns.ts`, never executing repo plugin code).
- Extend `framework/cns_doctor.py` (`DOC-10`) to detect installed OpenCode `plugins/cns.ts` presence/staleness cleanly.

## §2 — FinOps Prompt Cache Hit %, Session Auto-Attribution & Tiered Gemini 4 Pricing (`S1-02`)
<!-- eos:work S1-02 -->

- **Vendor-accurate Prompt Cache Hit % contract (shared with `S1-04`):**
  - Antigravity: `cache_read_tokens / (input_tokens + cache_read_tokens)` (when `input_tokens` is uncached input).
  - Claude Code: `cache_read_tokens / (input_tokens + cache_write_tokens + cache_read_tokens)`.
  - Codex: `cache_read_tokens / input_tokens` when `input_tokens` already includes `cached_input_tokens` (clamped safely to `[0.0, 1.0]`, zero double-counting).
  - Generic / other tools: `cache_read_tokens / (input_tokens + cache_write_tokens + cache_read_tokens)` (handling zero denominator cleanly as `None`).
  - **Leaderboard JSON fields (`build_finops_leaderboard()` / `cns usage leaderboard --json`):**
    - On every row in `rows`:
      - `cache_read_tokens`: int
      - `cache_write_tokens`: int
      - `cache_denom_tokens`: int
      - `cache_hit_ratio`: float (`0.0..1.0`, rounded to 4 decimals) or `None` when `cache_denom_tokens == 0`
      - `cache_hit_pct`: float (`0.0..100.0`, rounded to 1 decimal) or `None` when `cache_denom_tokens == 0`
    - On `summary`:
      - `cache_read_tokens`: int
      - `cache_write_tokens`: int
      - `cache_denom_tokens`: int
      - `cache_hit_ratio`: float or `None`
      - `cache_hit_pct`: float or `None`
- **Auto-attribute IDE / Antigravity session spend to cards:**
  - Auto-discover active IDE session ID (e.g. `ANTIGRAVITY_CONVERSATION_ID`, `CNS_SESSION_ID`, `EOS_SESSION_ID`, `CLAUDE_SESSION_ID`, `CODEX_THREAD_ID`, or artifact/brain conversation ID env) in `framework/epic.py` on `claim`, `verify`, and `release` when `--session-id` is not explicitly provided, persisting it in claim/usage metadata.
  - During `cns_finops_parsers.py` / `cns_finops.py` attribution, resolve `card_uid` first by explicit event `card_uid`, second by matching `session_id` to claimed/verified cards, and third by unambiguous single-card active claim-window fallback (strictly when exactly `1` card in the repo had an active claim window covering the event timestamp — never mis-attributing overlapping multi-card windows).
- **Tiered Gemini 4 Pricing (`DEFAULT_PRICING_FALLBACK`):**
  - Add `gemini-4-hydrogen-tiered-high` and sibling tiered Gemini 4 variants (`gemini-4-hydrogen-tiered-*`, `gemini-4-neon-tiered-*`, `gemini-4-carbon-tiered-*`, `gemini-4-helium-tiered-*`) to `DEFAULT_PRICING_FALLBACK` in `framework/cns_finops.py` so they resolve priced estimates cleanly instead of showing `No telemetry` / unpriced.

## §3 — Opt-In `cns site service` (`launchd`/`systemd --user`) & Upgrade Auto-Restart (`S1-03`)
<!-- eos:work S1-03 -->

- Extend `framework/cns_service.py` with:
  - Strictly opt-in loopback-only `dashboard` service management supporting single-repo and multi-repo `--repos` portfolio mode, `--port`, `--writable` / `--readonly`, `--no-open`, and `--dry-run`.
  - `restart_services()` supporting macOS `launchd` (`launchctl kickstart -k gui/<uid>/<label>` with safe bootstrap fallback) and Linux `systemd --user` (`systemctl --user restart <unit>.service`), plus `is_service_installed()` read-only detection.
  - Ergonomic `register_site_service_subcommand()` / `cmd_site_service()` helper supporting `cns site service install|uninstall|status|restart` (wired cleanly under `cns site` in `framework/epic.py`).
- Extend `scripts/install_global.py` (`--upgrade`) to detect whether the opt-in Dashboard service is already installed and gracefully restart it (zero daemons installed if not already opted in; `--no-restart-service` opt-out; zero host mutations during pytest or dry-run).

## §4 — Dashboard FinOps Cache Hit % UI, Opt-In Auto-Import IDE Costs & 14-Locale Sync (`S1-04`)
<!-- eos:work S1-04 -->

- **Strictly Opt-In Auto-Import IDE Costs:**
  - Config keys in `framework/cns_config.py` (`finops.auto_ingest_enabled: false` default OFF; `finops.auto_ingest_cooldown_minutes: 15`, bounded `5..1440`).
  - Expose in Dashboard Settings API (`GET/POST /api/settings`) and Settings UI (`framework/site_assets/index.html`, `app.js`, `styles.css`) with clear default-OFF zero-trust `$HOME` isolation copy.
  - When enabled in a writable Dashboard session, trigger throttled non-blocking repo-scoped `POST /api/finops/ingest` during refresh (strict in-flight guard, cooldown tracking, zero UI flicker or reload loops, zero background `$HOME` reads when OFF).
- **FinOps Prompt Cache Hit % UI:**
  - Add a **Cache Hit %** summary KPI card and a **Cache Hit %** column to the FinOps Leaderboard table reading `summary.cache_hit_pct` / `row.cache_hit_pct` (fallback `—` when null/absent).
- **14-Locale Localization:**
  - Translate every new/modified UI key natively across all 14 locales in `framework/site_assets/i18n/*.json` (RTL-safe, zero hardcoded English).

## §5 — v2.5.1 Docs, Assistant Knowledge, 14-Lang `docs/i18n/`, Gates 1–5B & Gate 6 Release (`S2-01`)
<!-- eos:work S2-01 -->

- Wire shared CLI glue (`cns site service` under `epic.py`, packaging in `pyproject.toml`), bump all manifests to `2.5.1`, update `CNS_WHATS_NEW`, `framework/CNS_ASSISTANT_KNOWLEDGE.md`, `$0` Chat Assistant (`framework/cns_control.py`), `docs/ARCHITECTURE.md`, `docs/PLATFORM_ARCHITECTURE_MAP.md`, `docs/CLI_REFERENCE.md`, `docs/INSTALLATION.md`, `docs/FAQ.md`, handbooks, `CHANGELOG.md`, `README.md`, `QUICKSTART.md`, `llms.txt`, all 14 `docs/i18n/` files, `specs/CNS_HOME.md`, and `docs/VERIFICATION.md`.
- Execute Release Playbook Gates 1–5B (AST/invariants, full pytest, Cross-Seam Bug Hunt, Cold Cross-Model `@verifier` `0 P0/P1/P2 PASS`, Gate 5B live `install.py --upgrade` + real-browser QA) and Gate 6 (standalone push -> green CI -> annotated tag `v2.5.1` -> GitHub Release / PyPI / MCP Registry / Discussion `#8` / `updates.swarmcns.ai/feed.atom` -> local `~/.cns` + plugin upgrade -> close epic & Inbox cards).
