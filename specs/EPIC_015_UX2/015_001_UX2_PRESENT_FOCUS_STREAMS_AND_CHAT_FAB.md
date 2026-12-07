# `015_001_UX2` — Architecture & UX Spec: Present-First Focus, Custom Kanban Streams CRUD, Pill Truncation & Zero-Occlusion Floating Chat FAB

---

## 1. Present-First Focus Engine & Timezone-Safe Recency (`S1-01`)

### 1.1 Root Cause of Current Defects
1. **ET vs. UTC 5-hour inversion:** `streams.py` emits `epic.updated_at` in local ET (`"2026-12-06 22:05"`), while card timestamps (`completed_at`, `claimed_at`) are ISO UTC (`"2026-12-07T00:52:00Z"`). String comparison after stripping `Z` caused an older UTC completion (`19:52 ET` = `00:52Z`) to sort ahead of a newer local-time epic update (`22:05 ET`).
2. **Static pinned selection during Auto-Refresh:** Clicking `Recent Epic` pinned a concrete string ID (e.g., `"EPIC_074_PRO"`), preventing Auto-Refresh from automatically jumping to a newly claimed or newly carded epic (e.g., `EPIC_088_AAO`).
3. **`0`-card epic blind spot:** While a brand-new epic is mid-initialization (`0` cards), `pickRecentEpicId()` could select it in Progress Map even though it has no graph nodes yet.

### 1.2 Exact Design Contract
- **Timezone-aware epoch comparator (`parseRecencyEpochMs(ts)`):**
  - If `ts` includes an explicit timezone (`Z` or `[+-]HH:MM`), parse directly via `Date.parse(iso)` (true UTC epoch ms).
  - If `ts` ends with `ET` / `EST` / `EDT`, convert using America/New_York offset (`EST` = `-05:00`, `EDT` = `-04:00`) or parse local wall time cleanly.
  - If `ts` is naive `YYYY-MM-DD HH:MM[:SS]`, parse via `new Date(year, month - 1, day, hh, mm, ss).getTime()` (local timezone, consistent with `streams.py`'s local mtime formatting) — never mixing naive local strings with stripped-`Z` UTC strings.
- **Unified Present-First Resolution (`pickPresentEpic(nodes, epics, opts)`):**
  - Excludes standing ledger epics (`isStandingLedgerEpic`: `CRM`/`WCH`/`IDE`/`NOT`/`PAP`) unless the repo contains *only* ledger epics.
  - When `opts.requireCards === true` (used by Progress Map & DAG), excludes `0`-card epics so the visualization never renders blank while a new epic is being scaffolded.
  - Priority order:
    1. **Actively running (`active > 0`: claimed / `in_progress`)** non-ledger epic (tie-break: most recent epoch ms, then most active cards, then highest `epic_num`) → returns `{ epicId, mode: "active" }`.
    2. **Most recently worked-on, carded, or finished** non-ledger epic (by true `parseRecencyEpochMs`, tie-breaking by highest `epic_num`) → returns `{ epicId, mode: "recent" }`.
  - Companion helper `pickHighestNumberEpicId(nodes, epics, opts)` returns the highest `epic_num` non-ledger epic (`Latest #`).
- **Auto-Follow Mode & Clear Controls Across All Views:**
  - Track `state.progressMapAutoFollow = true`, `state.dagAutoFollow = true`, and `state.epicsAutoFollow = true` by default.
  - Picking a specific epic manually from a dropdown sets `*AutoFollow = false` (pinning the user's explicit choice).
  - Clicking the quick-jump button re-enables `*AutoFollow = true` and snaps immediately to the present epic.
  - Dynamic button label: renders **`● Active Epic`** (with live cyan/green pulse dot) whenever `mode === "active"`, and **`Recent Epic`** when idle, with tooltip showing exact epic ID + timestamp.
  - When `highestEpicId` differs from `presentEpicId`, offer a compact secondary **`Latest #`** jump option (or tooltip-labeled pill) so users can jump between **Active/Recent** and **Highest #** in 1 click.
- **7-Tab Present-First Audit:**
  - **Overview:** Auto-follow present epic in Live Progress Map; Active Epics Radar sorted active/attention first then newest.
  - **Kanban:** `Recently Added` column #1 in `By Stream` mode + `● Active Epic` / `Recent Epic` quick-filter toggle.
  - **Epics & Specs:** Auto-opens to present epic (including brand-new `0`-card epics so Master Spec is readable immediately); `Recent` button + status filter pills.
  - **Graphs (Dependency DAG):** Auto-follow present epic when `>80` nodes + `● Active Epic` / `Recent Epic` button.
  - **Audit & Rules / Chronology / Board & Swarms:** Verify all three default newest-first with 0 stale scroll traps.

---

## 2. Live Progress Map Present-First Ordering & `Jump to Now` (`S1-02`)

- **Subway Map (`buildSubwayMapSvgString`) & Completion Grid (`buildCompletionGridSvgString`):**
  - Replace oldest-first `na - nb` epic row ordering with **Present-First** ordering:
    1. Epics with actively claimed / `in_progress` cards first
    2. Non-ledger epics sorted by `epic_num` descending (newest first, tie-break `updated_at` desc)
    3. Standing ledger epics (`CRM`/`WCH`/`IDE`/`NOT`/`PAP`) grouped at the bottom
  - Result: even in `All Epics (559 cards)` mode, the active and newest epics (`EPIC_088_AAO`, `EPIC_087_SP2`, `EPIC_074_PRO`) appear immediately at the top without scrolling past 80 completed epics.
- **Gantt Timeline (`buildGanttTimelineSvgString`):**
  - Sort scheduled lanes with actively running / most recently updated bars at the top (so present work is immediately above the fold) and keep `Unscheduled (no timestamps)` cleanly at the bottom.
- **`Jump to Now` / Focus Controls:**
  - Add a compact **`Jump to Now`** button inside the Progress Map toolbar (when in `Gantt Timeline`, scrolls the SVG viewport horizontally/vertically straight to the `Now` hairline; in `Subway Map` / `Completion Grid`, scrolls directly to the active/top present lane and flashes a brief focus highlight ring).

---

## 3. Kanban `Recently Added` Column & Truncated Pills (`S2-01`)

### 3.1 Virtual `Recently Added` Column
- In `By Stream` mode (when `state.kanbanStream === "all"`), prepend a built-in virtual column:
  - `key: "virtual:recently_added"`
  - `title: "Recently Added"`
  - `color: "#0ea5e9"` (sky/cyan accent)
  - `isVirtual: true` (cannot be deleted, only hidden or reordered via the existing `Columns ▾` manager and persisted per repo in `localStorage`).
- Populated from the currently filtered items sorted by creation/addition recency (`created_at` / `updated_at` epoch ms descending, tie-breaking by `epic_num` descending), showing the newest **20** items (or items added within the last 7 days, capped at 25 with `Show more`).
- Cards inside `Recently Added` remain clickable to inspect/edit/message, while drag-to-reprioritize is cleanly disabled inside the virtual cross-epic lane (with clear tooltip) so it never conflicts with single-epic queue priority dragging.

### 3.2 Pill / Chip Overflow Truncation Fix (`WATCHLIST-01` & Global `.k-card`)
- In `framework/site_assets/styles.css`:
  - Enforce `min-width: 0; overflow: hidden;` on `.k-card` and `.k-card-meta`.
  - Constrain `.k-card .pill` and `.inspector-dialog .pill`: `max-width: 100%; overflow: hidden; text-overflow: ellipsis; vertical-align: middle;` (using `display: inline-block` or inner span truncation so ellipsis renders reliably across Chrome, Safari, and Firefox without breaking `inline-flex` alignment).
- In `framework/site_assets/app.js` (`renderKanbanCard`):
  - Add `title="${esc(m)}"` on every CRM/Watchlist metadata pill and `title="#${esc(t)}"` on tag pills so hovering reveals the full untruncated text cleanly.

---

## 4. Custom Kanban Streams CRUD — Safe Create, Delete & Reassign (`S2-02`, `S2-03`)

### 4.1 Built-in vs. Custom Stream Classification
- Built-in / default streams (auto-discovered or lacking `custom: true` in `eos_repo_config.yaml` / `eos_local_streams.yaml`, plus reserved IDs `epics`, `ideas`, `crm`, `watchlist`, `notes`, `advisory`, `marketing`, `knowledge`) are **protected**:
  - `stream["deletable"] = bool(stream.get("custom")) and stream["id"] not in BUILTIN_STREAM_IDS` projected cleanly into `SNAP.streams`.
  - Built-in streams can **only be hidden** via `Columns ▾` — never deleted (`POST /api/stream/delete` returns `HTTP 403` `builtin_stream_protected`).

### 4.2 Backend API (`framework/eos_site.py`)
Both routes strictly enforce `_check_host`, `_check_csrf`, `ctx.writable`, `multi_user` actor matching (`_resolve_local_actor`), and path containment (`is_relative_to(repo_root)`):

1. **`POST /api/stream/create`**
   - Payload: `{ title: str, id?: str, color?: str, description?: str, private?: bool }`
   - Validates slug `^[a-z][a-z0-9_-]{1,31}$` (auto-slugified from `title` if omitted), rejects collisions with existing stream IDs or reserved built-in IDs (`409`).
   - Validates hex color (`^#[0-9a-fA-F]{6}$`, defaulting from `STREAM_PALETTE`).
   - Scaffolds a clean EOS epic directory under `specs/STREAMS/<slug>/EPIC_001_<TAG>/_eos/` (or `.eos-local/streams/<slug>/EPIC_001_<TAG>/_eos/` when `private: true`) using `epic.init_epic()` so **`+ Quick Add` can immediately add cards to the new stream** with full EOS validation!
   - Atomically appends the stream entry (`id`, `title`, `kind: eos_epics`, `path`, `color`, `description`, `custom: true`, `private: bool`) under `eos/eos_repo_config.yaml` (shared) or gitignored `eos/eos_local_streams.yaml` (private), preserving existing YAML keys cleanly.
   - Clears `streams.clear_caches()` and returns `{ ok: true, stream, snapshot_hash }`.

2. **`POST /api/stream/delete`**
   - Payload: `{ stream_id: str, card_action?: "reassign" | "archive_config_only", target_stream_id?: str, confirm?: bool }`
   - Rejects unknown stream (`404`), built-in/non-custom stream (`403`), or missing `confirm: true` (`400`).
   - Counts cards currently in the stream's epic(s):
     - **If `card_count == 0` (empty custom stream):** Removes the stream entry from `eos_repo_config.yaml` / `eos_local_streams.yaml` and removes only the empty auto-scaffolded `_eos/` stub directory (verifying strictly 0 cards and 0 user-created files inside `is_relative_to(repo_root)` before removing empty scaffold; if user files exist, removes config entry only and reports `files_preserved: true`).
     - **If `card_count > 0` (non-empty custom stream):**
       - Requires `card_action` (`"reassign"` or `"archive_config_only"`):
       - **`"reassign"`:** Requires valid existing `target_stream_id` (`!= stream_id`, must be an `eos_epics`-backed stream with a writable target epic). Under `epic_lock`, refuses if any card in the source stream is actively `in_progress` / claimed (`409`). Moves each card file cleanly into the target epic's `_eos/work/` (auto-renumbering card ID cleanly if an ID collision exists in the target epic and recording a History note `"Reassigned from stream <src> (<old_id>)"`), runs `checkpoint` on the target epic, removes the source stream from config, and returns `{ ok: true, moved_cards: [...], target_stream_id }`.
       - **`"archive_config_only"`:** Removes the stream from config only, keeping all files untouched on disk (`files_preserved: true`).

### 4.3 Kanban UI (`S2-03`)
- **`+ New Stream` button** in Kanban toolbar (when `RUNTIME.writable`) and inside `Columns ▾` popover footer → opens clean `<dialog>` modal (Stream Name, Color swatches, Description, Private local-only toggle).
- **Delete Stream control:** Shown inside `Columns ▾` popover (and hover action on custom column headers) strictly for `stream.deletable === true` streams. Built-in streams display a subtle lock/hide hint (`Default stream — use Hide instead`).
- **Delete / Reassign Modal:**
  - Empty custom stream: crisp 1-click confirmation (*"Delete empty custom stream `<name>`?"*).
  - Non-empty custom stream (`N` cards): clear radio choice:
    1. **Reassign all `N` cards to another stream** (with `<select>` dropdown of eligible target streams)
    2. **Remove from Dashboard only** (keep all files & cards safely on disk)
    3. **Cancel**

---

## 5. Zero-Occlusion Floating EOS Assistant FAB (`S3-01`)

Modeled directly on the proven `.help-fab` non-occlusion architecture:

1. **Floating Bottom-Right Launcher (`#chatFabBtn`):**
   - Fixed bottom-right pill (`position: fixed; right: 20px; bottom: calc(20px + env(safe-area-inset-bottom, 0px)); z-index: 45;`), crisp accent/surface contrast in both Light and Dark themes, subtle chat icon + `EOS Chat` label (collapses to compact icon on narrow viewports `<720px`).
   - Includes a subtle hover-revealed hide option (or toggle in `Settings` persisted in `localStorage` `eos_chat_fab_hidden`), while the topbar `EOS Chat` button remains available as a reliable fallback.
2. **Guaranteed Zero-Occlusion Safeguards:**
   - **Scrollable bottom clearance:** Add `padding-bottom: 84px; scroll-padding-bottom: 96px;` to `.main`, `.kanban-col-body`, and `.epic-sidebar` so the last card, button, or row on any view always scrolls cleanly above the FAB.
   - **Auto-hide under drawers & modals:** Pure CSS rule:
     ```css
     body:has(#chatDrawer:not([hidden]), dialog[open], .k-cols-menu:not([hidden]), .export-dropdown:not([hidden])) .chat-fab {
       display: none;
     }
     ```
     so the FAB NEVER obscures modal `Submit`/`Cancel` buttons, the open Chat Drawer, or open dropdown popovers.
   - **Toast clearance:** Offset `.toast-stack` above the FAB (`bottom: 80px`) so toast notifications and the FAB never overlap.
   - **Accessibility & Motion:** Full `aria-label`, `title` tooltip, keyboard focus ring, and `@media (prefers-reduced-motion: reduce)` compliance.

---

## 6. Verification & `v1.0.8` Ship Criteria (`S4-01`)

1. Backend tests (`tests/test_stream_crud_v108.py`): CSRF/Host/read-only/multi-user gates, path traversal rejection, built-in stream `403`, empty custom stream delete, non-empty stream card reassignment (including ID-collision auto-renumbering & claimed-card `409` refusal), and `archive_config_only`.
2. Frontend Node tests (`tests/test_portfolio_and_ui_v10.py`): ET-vs-UTC `parseRecencyEpochMs`, Auto-Follow `● Active Epic` / `Recent Epic`, `0`-card Progress Map guard, newest-first `All Epics` Progress Map ordering, `Recently Added` virtual column, `.pill` truncation CSS, and `.chat-fab` non-occlusion CSS rules.
3. Live headless Chrome `1440×900 @2x` visual inspection (Light & Dark modes) verifying zero overflowing Watchlist pills, `Recently Added` column, Progress Map present-first ordering, Custom Stream modal, and non-occluding bottom-right Chat FAB.
4. Full local gate: `node --check`, `python -m pytest -q`, `scripts/check_eos_invariants.py`, `scripts/export_eos_tables_to_lean.py --check`, `epic.py doctor --no-global --strict`, `check-rules --strict`, `stale --strict`, `validate --strict --epic examples/EPIC_001_DEM`, plus `v1.0.8` version sync across all repo surfaces.
