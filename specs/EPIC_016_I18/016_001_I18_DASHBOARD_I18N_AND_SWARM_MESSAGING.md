# 016_001_I18 — Dashboard 14-Language Localization (i18n + RTL) & Direct-to-Live-Swarm Messaging Specification

## 1. Supported 14 Locales (`framework/site_assets/i18n/locales.json`)

| # | Code | Native Name | English Name | Direction | BCP-47 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | `en` | English | English | `ltr` | `en-US` |
| 2 | `es` | Español | Spanish | `ltr` | `es` |
| 3 | `fr` | Français | French | `ltr` | `fr` |
| 4 | `de` | Deutsch | German | `ltr` | `de` |
| 5 | `pt` | Português | Portuguese | `ltr` | `pt` |
| 6 | `ja` | 日本語 | Japanese | `ltr` | `ja` |
| 7 | `zh` | 简体中文 | Chinese (Simplified) | `ltr` | `zh-Hans` |
| 8 | `zh-TW` | 繁體中文 | Chinese (Traditional) | `ltr` | `zh-Hant` |
| 9 | `ar` | العربية | Arabic | `rtl` | `ar` |
| 10 | `ko` | 한국어 | Korean | `ltr` | `ko` |
| 11 | `hi` | हिन्दी | Hindi | `ltr` | `hi` |
| 12 | `it` | Italiano | Italian | `ltr` | `it` |
| 13 | `nl` | Nederlands | Dutch | `ltr` | `nl` |
| 14 | `he` | עברית | Hebrew | `rtl` | `he` |

Locale normalization rules:
- Case-insensitive with `_` → `-` normalization.
- Traditional Chinese markers (`tw`, `hk`, `mo`, `hant`) map to `zh-TW`; all other `zh*` map to `zh`.
- Legacy ISO codes `iw` → `he` and `in` → `hi`.
- Any unknown locale falls back cleanly to `en`.

---

## 2. Dashboard i18n Architecture (`S1-02`, `S2-01`, `S3-01..S3-03`)

### 2.1 Storage & Asset Packaging
- Canonical translation catalogs live in `framework/site_assets/i18n/<code >.json` (flat dot-delimited JSON key-value maps, UTF-8, sorted keys, e.g. `"tabs.overview": "Overview"`, `"kanban.empty_col": "No cards in {column}"`).
- Metadata catalog lives in `framework/site_assets/i18n/locales.json`.
- Because `scripts/install.py` and `scripts/install_global.py` both copy `framework/` recursively via `rglob("*")`, all 14 JSON catalogs are automatically packaged and SHA-256 manifest-hashed into `EOS_MANIFEST.json` and `OFFICIAL_MANIFEST.json`.

### 2.2 Delivery in Live Server (`site serve`) vs. Static Build (`site build`)
- **Live Server (`framework/eos_site.py`):**
  - Injects `window.__EOS_I18N_META__` (`locales.json`) and `window.__EOS_I18N_EN__` (`en.json`) inline in `index.html` for instant zero-FOUC first paint.
  - Exposes read-only allowlisted endpoint `GET /api/i18n/<locale>.json` (and `/r/<repo_id>/api/i18n/<locale>.json` / `/api/repos/<repo_id>/i18n/<locale>.json` if needed; root `/api/i18n/<locale>.json` works identically across single-repo and Portfolio mode).
  - Security: Strictly validate `<locale>` against the exact allowlist of 14 codes before resolving `(ASSETS_DIR / "i18n" / f"{code}.json").resolve()` + `is_relative_to(I18N_DIR)` — return `404` on any unknown code, dot-segment, or traversal attempt. Return `Content-Type: application/json; charset=utf-8` with `Cache-Control` / `ETag`.
- **Offline Single-File Static Build (`epic.py site build`):**
  - Inlines all 14 catalogs compactly into `window.__EOS_I18N_BUNDLES__` (with `</` safely escaped as `<\/`) so standalone `file://` HTML exports support instant 14-language switching with zero server required.

### 2.3 Frontend i18n Runtime & Early Boot
- **Early `<head>` boot script (`index.html`):** Reads `localStorage.getItem("eos-ui-locale")` (falling back to `navigator.languages` / `navigator.language` -> `en`), immediately sets `document.documentElement.lang` (BCP-47) and `document.documentElement.dir` (`rtl` for `ar`/`he`, else `ltr`) before first paint so RTL users never see a layout flip flash.
- **Runtime API in `app.js` (also exposed for Node unit testing):**
  - `normalizeLocale(raw)`, `detectBrowserLocale()`, `getLocaleMeta(code)`, `getCurrentLocale()`, `t(key, vars)` (interpolates `{name}` placeholders cleanly; falls back to `en` catalog then key if missing; never throws).
  - `formatLocalizedNumber(n)`, `formatLocalizedDate(dateOrIso, opts)` backed by `Intl.NumberFormat` / `Intl.DateTimeFormat` with active `bcp47` tag and safe fallback.
  - `setLocale(code)`: loads `/api/i18n/<code>.json` if not cached (or reads from `window.__EOS_I18N_BUNDLES__`), caches in memory, saves `localStorage.setItem("eos-ui-locale", code)`, updates `<html lang dir>`, re-applies static `data-i18n*` DOM attributes (`applyStaticI18n()`), updates document title, and re-renders active Dashboard views + open modals/drawers immediately with zero page reload.

### 2.4 Easy Language Switcher in Settings (Always Accessible)
- **Make `#settingsBtn` always visible** in `index.html` / `app.js` — in `--writable`, read-only `site serve`, AND static `site build` modes!
- Place **Language & Display** right at the top of the Settings modal (`#settingsLanguageSelect`), listing all 14 languages with native + English names (e.g. `English`, `Español (Spanish)`, `Français (French)`, `Deutsch (German)`, `Português (Portuguese)`, `日本語 (Japanese)`, `简体中文 (Chinese Simplified)`, `繁體中文 (Chinese Traditional)`, `العربية (Arabic)`, `한국어 (Korean)`, `हिन्दी (Hindi)`, `Italiano (Italian)`, `Nederlands (Dutch)`, `עברית (Hebrew)`) plus a concise note that language preference saves automatically to this browser.
- Changing `#settingsLanguageSelect` applies immediately (no Save button required, instant live switch + brief localized toast confirmation) and preserves the open Settings modal cleanly translated in the newly selected language!
- Keep the AI Assistant Provider/Model form in Settings gated on `RUNTIME.settings_api` (showing a clean localized note when in read-only/static mode).

### 2.5 Full UI String Coverage & Boundaries
- **Translate 100% of Dashboard UI chrome:**
  - Topbar (`brand`, `Portfolio`, search placeholder/clear, `⌘K`, `+ Quick Add`, `Inbox`, `Export ▾`, `🔔 Alerts`, `EOS Chat`, `Settings`, `Auto-Refresh`, `Refresh`, `System / Light / Dark`), all 6 core tabs + `Board & Swarms` + `Modules ▾` + `Collapse All / Expand All`.
  - Overview KPI cards, Progress Map (`Subway Map`, `Completion Grid`, `Gantt Timeline`, `Jump to Now`, `Active Epic`, `Recent Epic`, `Latest #`, `Color by Status / Agent`, `Embed`, `Export SVG/PNG`, legend labels, tooltips).
  - Kanban (`By Status`, `By Stream`, `Recently Added`, `Columns ▾`, `+ New Stream`, custom stream create/delete/reassign modals, Hide-only hints, status/priority badges, filters, empty states, card action buttons).
  - Epics & Specs (sidebar search, status filter pills `All/Open/Attention/Complete/Deferred`, reader headers, cost/time labels, file metadata).
  - Graphs (`Dependency DAG`, `Knowledge Graph`, controls, legends, zoom/reset/minimap labels).
  - Audit & Rules (Decisions, Owner Inbox, Evidence/Stale Audit, Rule Health `check-rules` table/headers/refresh).
  - Chronology (filters, group headers, event labels).
  - Board & Swarms (Team Members, Active Sessions, Recently Completed, Main Agent Stream, Sentinels, Master Orchestrator, Direct to You Inbox `FYI` / `Decision Needed`, `Mark Read`, Moderation Queue, Identity & Team Governance modal, Community Applications).
  - Modules views (`theory`, `lean`, `experiments`, `releases`, `ops` UI chrome & KPI labels).
  - Modals, drawers & widgets: Card Inspector, Edit Card modal, Quick Add / Template / Blueprint picker, Command Palette (`↑↓ navigate · ↵ select · Esc close`), Portfolio drawer, Embed modal, Trust & Sandbox modal, Server Restart banner, EOS Chat drawer (`History`, `New Chat`, `Model`, `Close`, subtitle, placeholder, `Send`) + Floating Chat FAB, Toasts, and `eos-widget.js` (`<eos-progress-map>` optional `locale` attribute defaulting to `en` / browser locale with safe zero-`innerHTML` DOM APIs).
- **Do NOT translate repository data:** Epic IDs (`EPIC_016_I18`), card IDs (`S1-01`), Git SHAs, file paths, YAML keys, CLI commands, user/agent handles, and user-authored Markdown card/spec prose stay verbatim and wrapped in LTR isolation (`dir="ltr"`) where embedded in RTL views.

### 2.6 RTL Layout Support (`ar` & `he` in `styles.css`)
- Logical CSS adjustments + `[dir="rtl"]` rules covering:
  - Topbar flex ordering & search input clear/shortcut icon placement (left side in RTL).
  - Kanban horizontal board & column headers (`←`/`→` reorder arrows flip logically).
  - Epics & Specs sidebar border/gutter mirroring.
  - Chat drawer & Floating Chat FAB docking on the inline-end (left side in RTL) and toast stack mirroring.
  - Code spans, `<pre>`, card IDs, file paths, and numeric telemetry badges (`direction: ltr; unicode-bidi: isolate;`).
  - Zero horizontal overflow or clipped buttons at `1440×900` in both Light and Dark themes.

---

## 3. Direct-to-Live-Swarm Messaging Rule & `--to-epic` Routing (`S1-01`, Promoted from `IDE-07`)

### 3.1 Agent Operating Rules (`instructions/EOS_AGENT_RULES.md` §8.6 & `instructions/AGENTS.example.md`)
Add an explicit **Message Live Swarms Directly (Never Ask Humans to Copy-Paste Into Running Chats)** rule:
1. Before suggesting that the user copy-paste an update, approval, or ops finding into another chat, the agent **MUST** run `epic.py board presence` to inspect active sessions.
2. **If a live session is active for the target epic/swarm:**
   - **Already authorized / non-approval update:** Send it directly via `epic.py board post --to-epic <EPIC_ID> --priority high --kind directive|handoff --message "..."` (or `--to @<agent>`) and report the posted `MSG-...` ID and live recipient(s).
   - **Needs human approval first:** Ask clearly under `## Decisions for you` and explicitly state: *"Once you approve, I will post this directly to the running `<EPIC>` swarm on the EOS message board (no copy-pasting needed)."* Send immediately on approval.
3. **Copy-paste prompts only when:** launching a **brand-new** session, no live session exists on `board presence`, or a hard boundary prevents direct delivery (explicitly stating why).
4. Reinforce that running swarm coordinators run `epic.py board read --unread` between waves alongside automatic `📣 OWNER PRIORITY DIRECTIVES` banners.

### 3.2 CLI Ergonomics (`framework/epic.py` & `framework/eos_board.py`)
- Add optional `--to-epic <EPIC_ID>` flag to `epic.py board post`:
  - Resolves live active agents in `.eos-board/presence.json` whose `epic` matches `<EPIC_ID>` (status `active` / non-released, excluding sender).
  - Populates `to` automatically (targeting the active coordinator/agent handle(s), or `@all` scoped to `--epic <EPIC_ID>` if multiple active agents without a single coordinator) and returns resolved `resolved_recipients` in `--json` / human output.
  - If **no** live session is active on `<EPIC_ID>`, fails cleanly (or returns clear offline guidance recommending `epic.py inbox add` or a fresh-session prompt — unless `--allow-offline` is explicitly passed so scripts can still queue on the board intentionally).
- Document in `docs/handbooks/LOCAL_METASWARM_HANDBOOK.md` and `framework/EOS_ASSISTANT_KNOWLEDGE.md`, and verify in `tests/test_direct_swarm_messaging_v110.py`.

### 3.3 Proactive Multi-Swarm Program Orchestrator Offer (`--role program-lead`)
Add an explicit rule to `instructions/EOS_AGENT_RULES.md` (§8.6 / §8.8) and `instructions/AGENTS.example.md`:
- **Trigger:** Whenever an agent creates, launches, or detects **`>= 2` concurrent or Sentinel-chained swarms** working on the same program or epic chain (e.g. `Swarm 1 -> Swarm 2` via `epic.py sentinel`, or `>= 2` active swarms visible in `epic.py board presence`), **and no `--role program-lead` session is already active** on `.eos-board/presence.json`:
  - **MUST proactively ask under `## Decisions for you`:**
    1. **Stay in this chat as Program Orchestrator (`--role program-lead`):** Register `--role program-lead` immediately in the current chat, set up a calm recurring read-only/board-steering check (`15–20 min` via `schedule`, strict non-collision: never edit/commit/push repo files while execution swarms hold cards), monitor stalls/gates/CI/sentinel handoffs, and steer active swarms via `epic.py board post --to-epic <EPIC_ID>`.
    2. **Open a fresh Program Orchestrator chat:** Provide a self-contained, ready-to-paste `--role program-lead` launch prompt tailored to the active/chained epics, specs, sentinels, and strict non-collision contract.
    3. **Skip orchestrator:** Let the swarms run standalone.
- **Zero overhead for single swarms:** Do **not** offer a Program Orchestrator for a single standalone swarm (keep solo/single-swarm flows quiet).
- Also document in `docs/handbooks/LOCAL_METASWARM_HANDBOOK.md` and verify rule text presence in `tests/test_direct_swarm_messaging_v110.py`.

---

## 4. Verification & Release Gate (`S4-01`)

1. **Automated i18n & security tests (`tests/test_i18n_v110.py`):**
   - 100% key parity across all 14 locale JSONs vs. `en.json` (zero missing, zero extra, zero empty).
   - 100% `{placeholder}` token parity across all 14 locale JSONs.
   - Zero untranslated copies of non-technical English strings (threshold check excluding technical tokens like `Kanban`, `JSON`, `SVG`, `PNG`, `EOS`, `Git`).
   - `/api/i18n/<locale>.json` returns `200` for all 14 codes and `404` for unknown/traversal inputs (`../`, `en.json`, `xx`).
   - `epic.py site build` embeds all 14 catalogs compactly and passes zero-CDN / XSS invariants.
   - Node runtime verification of `normalizeLocale`, `detectBrowserLocale`, `t()`, `setLocale()`, `dir="rtl"` for `ar`/`he`, and Settings switcher rendering.
2. **Live Headless Chrome `1440×900 @2x` Visual QA:**
   - Verify `en`, `de` (long German strings), `ja` (CJK), `ar` (RTL Light + Dark), and `he` (RTL) across Overview, Kanban, Settings Language Switcher, Epics & Specs, and EOS Chat.
   - Assert `0` console errors, `0` page errors, `0px` horizontal overflow, clean RTL layout mirroring, and package final screenshots in a gitignored HTML showcase deck (`internal/screenshots/EPIC_016_I18_i18n_v110_deck.html`).
3. **Cold Cross-Model `@verifier` Audit & `EOS v1.1.0` Release:**
   - Full `pytest -q`, `scripts/check_eos_invariants.py`, `scripts/export_eos_tables_to_lean.py --check`, `epic.py doctor --no-global --strict`, `epic.py check-rules --strict`, `epic.py stale --strict`, `epic.py validate --strict --epic examples/EPIC_001_DEM`, and `epic.py validate --strict --epic specs/EPIC_016_I18`.
   - Sync `EOS_VERSION = "1.1.0"` across all version surfaces, push to `main`, confirm 5/5 green GitHub Actions CI, create & push annotated tag `v1.1.0`, publish GitHub Release `v1.1.0` (Latest), update Discussion `#5`, and upgrade `~/.eos/trusted/`.
