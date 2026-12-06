# 012_000_UIV — Dashboard IA Overhaul, Live Subway/Grid/Gantt Map, Multi-Repo Portfolio & Visual QA

**Epic:** `specs/EPIC_012_UIV`  
**Depends On:** `EPIC_008_BPL`, `EPIC_009_MOD`, `EPIC_010_LEN`, `EPIC_011_COM`, `EPIC_014_ORC`  
**Target Release:** EOS `v1.0.0`

---

## 1. Goal: Cleaner Navigation, Visual Progress Radar, Multi-Repo Control & 100% CLI Parity

Solve top-level tab crowding while surfacing every new `v0.9`–`v1.0` capability cleanly in the zero-CDN, single-file local Mission Control Dashboard (`framework/eos_site.py` + `framework/site_assets/{index.html,app.js,styles.css}`).

---

## 2. Information Architecture Overhaul (9 Crowded Tabs → 6 Core + Conditional Live Tab + `Modules ▾`)

1. **Merge `Dependency Graph` + `Knowledge Graph` → `Graphs` (`#tab-graphs`):** Segmented sub-switch (`Dependency DAG` | `Knowledge Graph`); preserve legacy `#dag` and `#knowledge` deep links and `stopDagRuntime()` cleanup.
2. **Rename `Decisions & Audit` → `Audit & Rules`:** Houses Decisions, Owner Inbox, Follow-Ups/Evidence, and the new collapsible **Rule Health (`check-rules`)** card (`RL-01`..`RL-09` grouped by 4-Layer Precedence with 1-click Refresh).
3. **Core Tab Strip:** `Overview` · `Kanban` · `Epics & Specs` · `Graphs` · `Audit & Rules` · `Chronology` (+ conditional `Board & Swarms` when board activity/multi-user is active).
4. **Dynamic `Modules ▾` Menu (0 DOM when unused):** Placed in `.tabs-bar` *outside* the scrollable `.tabs` `<nav>` so dropdowns never clip; appears only when `SNAP.meta.enabled_modules` is non-empty (`theory`, `lean`, `experiments`, `releases`, `ops`) and renders each module's declarative JSON data view cleanly.

---

## 3. Hero & New Surface Specifications

1. **Overview Live Visual Progress Map (`Subway Map` | `Completion Grid` | `Gantt Timeline`):**
   - Collapsible hero panel directly under `.kpi-grid` (auto-hidden if 0 cards; auto-scoped to active epic if `>80` cards).
   - **3 pure-SVG view modes:**
     - `Subway Map`: stage/proof-branch metro rails (`depends_on` paths), solid green completed stations, pulsing live-train rings for claimed/`in_progress` cards, red blocked stops, dashed open `todo`/`sorry` nodes.
     - `Completion Grid`: dense epic-grouped tile heatmap (`18×18px`) scaling cleanly to `500+` cards.
     - `Gantt Timeline`: pure-SVG bars from card `created`, `claimed_at`, and `updated_at` timestamps + live pulsing "in-flight now" bar to `Now` hairline + orthogonal `depends_on` connectors (explicit unscheduled markers for undated cards — never fabricating dates).
   - **`Color by Status` vs. `Color by Agent / User` toggle:** Deterministic FNV-1a hash mapping active agents/users to 8 WCAG-AA light/dark `--actor-0..7` tokens + inline live legend.
   - Delegated hover tooltips + click-to-open Card Inspector + PNG/SVG export + **1-click `Embed` button** (opening a copy-ready modal with `<iframe>` (`embed.html`), `<eos-progress-map>` (`eos-widget.js`) Web Component, optional `https://` "Apply to Join Swarm" URL, and GitHub Actions auto-refresh workflow snippets); backed by `SNAP.progress_map` (shared with `site export-public`).
2. **Multi-Repo Portfolio Switcher (`epic.py site serve --repos repoA repoB ...`):**
   - Frozen boot-time `dict[str, RepoContext]` keyed by canonical slug (`404` on miss — zero path joining), per-repo `HMAC(boot_secret, repo_id)` CSRF tokens, per-repo `--writable-repos <id>` flags (default read-only), and startup `verify_repo_security()` forcing unverified/critical-failed repos read-only with visible warning banner.
   - Header repo switcher dropdown + **Portfolio Overview `<dialog>` drawer** showing per-repo active swarms, open bugs, unread Human Attention counts, and Sentinels.
3. **Overnight Sentinels, Master Orchestrator & Actionable Human Inbox (`Board & Swarms`):**
   - Live `PENDING` / `READY` / `BLOCKED` Sentinel pills, `ci_verified_green`, short `head_sha`, `error_summary`, and 1-click `Set READY`/`Set BLOCKED`/`Clear` in `--writable` mode (plus 1-line Overview alert pill when any sentinel is `PENDING`/`BLOCKED`); plus a collapsible **Metaswarm Master Orchestrator** status card (shown when `orchestrator.enabled` or multi-user active) displaying effective policy ceiling (`Master` + `Project`), recent adjudications/skeptic checks, circuit-breaker status, and pending `escalate_and_wait` items.
   - **Clear Action-Intent Badges & Click-to-Mark-Read on `Direct to You (@owner)`:** Distinguish informational messages (`note`, `handoff`, `answer`, `checkin`) with a calm **`FYI · No Action Needed`** pill vs. actionable messages (`question`, `request`, `proposal`, `escalation`, `warning`, `directive`) with a prominent **`Decision / Reply Needed`** pill. Add 1-click **`✓ Mark Read`** / **`Mark All Read`** + click-to-mark-read: in `--writable` mode calls `POST /api/board/ack` (persisting read cursor & clearing the header `Inbox` badge); in read-only mode marks read cleanly in browser `localStorage` (clearing the visual unread badge immediately with a subtle read-only tooltip).
   - **Opt-In Browser Desktop Alerts (`🔔 Alerts` toggle in header/Settings):** Uses native HTML5 `Notification` API (zero deps, strictly opt-in via user click, deduplicated by event ID in `localStorage`) to fire OS desktop notifications whenever live auto-refresh detects a new `Decision / Reply Needed` message, `Awaiting Owner` card, Sentinel turning `READY`/`BLOCKED`, Metaswarm `PAUSED`, or an Epic reaching `100%` completion — clicking the alert focuses the Dashboard and opens the relevant tab/card.
4. **Community Applications Review Queue (`Board & Swarms`):** Rendered strictly when `community.applications_enabled && isLeader`; click applicant to inspect GitHub/hardware/statement and `Accept` or `Decline` with message.
5. **Interactive "+ From Template" Picker (`+ Quick Add` Modal):** Dropdown offering `Blank Card`, all 10 built-in card templates, and blueprint quick-apply (`userTouchedDetails` guard preserves manual edits).
6. **Per-Card & Per-Epic Cost/Time Telemetry Rollup:** Zero extra pills on `.k-card`; surfaced cleanly in Overview KPI sub-lines, Epics reader header (`tokens · $USD · wall-clock`), and Card Inspector metadata grid.
7. **Accessibility & Theme Parity:** Full Light + Dark CSS token parity and `@media (prefers-reduced-motion: reduce)` freezing pulse animations.

---

## 4. Mandatory Visual Self-Verification (`S2-02`)

Every new UI surface MUST be visually inspected via headless Chrome (`1440×900 @2x`, Light & Dark modes, plus `1180×900` overflow check, `0` console errors, `0` external CDN requests), producing refreshed `v1.0.0` Dashboard screenshots and an `EPIC_012_UIV` UI Highlight Deck built by `epic.py showcase build`.
