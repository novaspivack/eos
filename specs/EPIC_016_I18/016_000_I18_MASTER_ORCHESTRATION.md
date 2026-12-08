# 016_000_I18 — Master Orchestration: EOS v1.1.0 (14-Language Dashboard i18n + RTL & Direct-to-Live-Swarm Messaging)

> **Live State:** Live card status, active claims, and dependency DAG live exclusively in `_eos/STATE.md`, `_eos/work/<ID>.md`, and `_eos/generated/DAG.md` (never duplicate checkboxes here).

## Goal

Ship **EOS `v1.1.0`** delivering two high-impact user-experience upgrades while preserving EOS's strict zero-CDN, zero-dependency (`Python 3.10+` stdlib + `PyYAML`, vanilla HTML/CSS/JS) architecture:

1. **14-Language EOS Dashboard UI Localization (`i18n` + Full RTL):** Every user-facing word in the EOS Dashboard (tabs, controls, KPIs, Kanban, Epics & Specs, Graphs, Progress Map, Audit & Rules, Chronology, Board & Swarms, Modules views, Settings, Command Palette, Portfolio drawer, Inspector, Quick Add/Templates/Blueprints, Export, EOS Chat drawer/FAB, Toasts, and embed widget) renders natively in **14 major languages** with an easy, always-accessible **Language Switcher in Settings** (zero page reload, persisted in `localStorage`, browser-locale auto-detection, full `dir="rtl"` layout for Arabic and Hebrew).
2. **Direct-to-Live-Swarm Messaging Rule, `--to-epic` Routing & Proactive Multi-Swarm Orchestrator Offer (promoted from `IDE-07`):** Agents and ops watchers check `epic.py board presence` first and deliver authorized updates directly to live swarms via `epic.py board post --to-epic <EPIC_ID>` (or explicitly promise direct board delivery upon approval) instead of asking humans to locate running chats and manually copy-paste — AND whenever `>= 2` concurrent or Sentinel-chained swarms are active/planned with no `--role program-lead` present, agents proactively offer to either stay in the current chat as the Program Orchestrator (`--role program-lead`) or output a ready-to-paste prompt for a fresh Program Orchestrator chat.

## Authoritative Specs

- [016_001_I18_DASHBOARD_I18N_AND_SWARM_MESSAGING.md](016_001_I18_DASHBOARD_I18N_AND_SWARM_MESSAGING.md) — Complete architecture, 14-locale manifest, i18n runtime/server/static-build contract, RTL CSS contract, Direct-to-Live-Swarm Messaging rule & CLI spec, and verification gates.

## Wave & Parallelism Plan

| Wave | Cards | Parallelism | Disjoint File Ownership | Gate |
| :--- | :--- | :--- | :--- | :--- |
| **Wave 1 (Foundation)** | `S1-01`, `S1-02` | 2 parallel workers | `S1-01`: `instructions/`, `framework/epic.py`, `framework/eos_board.py`, handbook + test · `S1-02`: `framework/eos_site.py`, `index.html`, `styles.css`, `site_assets/i18n/{locales,en}.json` | `G1` |
| **Wave 2 (UI Extraction)** | `S2-01` | 1 dedicated owner | `framework/site_assets/app.js`, `framework/site_assets/eos-widget.js`, `framework/site_assets/i18n/en.json` | `G2` |
| **Wave 3 (13-Locale Translations)** | `S3-01`, `S3-02`, `S3-03` | 3 parallel workers | `S3-01`: `es/fr/de/pt/it/nl.json` · `S3-02`: `ja/zh/zh-TW/ko/hi.json` · `S3-03`: `ar/he.json` | `G3` |
| **Wave 4 (QA, Verifier & Release)** | `S4-01` | Coordinator + cold `@verifier` | `tests/test_i18n_v110.py`, Chrome LTR+RTL visual QA + showcase deck, `v1.1.0` docs/version sync, green CI, tag, GitHub Release & Discussion `#5` | `G4` |

## Standing Invariants

- **Zero external CDNs or runtime dependencies:** Pure stdlib + `PyYAML` on backend, pure vanilla JS/CSS on frontend; zero external font/i18n CDN loads; zero `innerHTML` regressions in `eos-widget.js` / `embed.html`.
- **Works in ALL 3 Dashboard modes:** Live `--writable`, live read-only (`site serve`), and offline single-file static build (`site build`) must all expose the Settings Language Switcher and render all 14 languages cleanly.
- **No silent untranslated strings or broken placeholders:** Automated CI parity gate enforces 100% key and `{placeholder}` parity across all 14 locale JSON catalogs.
- **Zero-touch on unrelated repos:** All work stays strictly inside this repository root with universal terminology (no source-project strings or machine-local paths).
