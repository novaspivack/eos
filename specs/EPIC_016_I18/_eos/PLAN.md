# Plan — EPIC_016_I18 (EOS v1.1.0)

## Stages & Gates

- **Stage `S1` (Foundation — Wave 1, parallel):**
  - `S1-01` — Direct-to-Live-Swarm Messaging Rule & `board post --to-epic` routing (promoted from `IDE-07`).
  - `S1-02` — Core Dashboard i18n runtime, `/api/i18n/` + static build bundling, always-available Settings Language Switcher, RTL CSS, and initial `en.json` / `locales.json`.
  - **Gate `G1`:** `S1-01` and `S1-02` merged and passing targeted tests + `check_eos_invariants.py`.
- **Stage `S2` (Full UI String Extraction — Wave 2, single owner):**
  - `S2-01` — Wire every user-facing string in `framework/site_assets/app.js` and `framework/site_assets/eos-widget.js` to `t()` and finalize canonical `framework/site_assets/i18n/en.json`.
  - **Gate `G2`:** `en.json` frozen, zero hardcoded UI prose remaining in `index.html`/`app.js`, `node --check` + existing UI tests green.
- **Stage `S3` (13-Locale Native Translations — Wave 3, 3 parallel workers):**
  - `S3-01` — European locales: `es`, `fr`, `de`, `pt`, `it`, `nl`.
  - `S3-02` — Asian locales: `ja`, `zh`, `zh-TW`, `ko`, `hi`.
  - `S3-03` — RTL locales: `ar`, `he` (plus any RTL layout polish uncovered while testing Arabic/Hebrew strings).
  - **Gate `G3`:** All 14 locale JSON catalogs present with 100% key and `{placeholder}` parity against `en.json`.
- **Stage `S4` (Parity Tests, Chrome LTR/RTL QA, Cold Verifier & `v1.1.0` Release — Wave 4):**
  - `S4-01` — Automated i18n/security test suite (`tests/test_i18n_v110.py`), Live Headless Chrome `1440×900 @2x` visual QA (LTR + RTL, Light + Dark) + UI showcase deck, cold cross-model `@verifier` audit, `EOS v1.1.0` version/docs sync, green CI, tag `v1.1.0`, GitHub Release (Latest), Discussion `#5`, and `~/.eos/trusted/` upgrade.
  - **Gate `G4`:** Full suite green, 5/5 CI green, `v1.1.0` live on GitHub Releases & Discussions, `EPIC_016_I18` marked `status: complete`.
