# `EPIC_015_UX2` — Master Orchestration: Dashboard `v1.0.8` Present-First Focus, Custom Kanban Streams CRUD, Pill Overflow Fix & Floating EOS Assistant

- **Epic ID:** `EPIC_015_UX2`
- **Target Release:** `EOS v1.0.8`
- **Live State & Cards:** `specs/EPIC_015_UX2/_eos/STATE.md` and `specs/EPIC_015_UX2/_eos/work/*.md` (never duplicate live status here)
- **Primary Design Spec:** `specs/EPIC_015_UX2/015_001_UX2_PRESENT_FOCUS_STREAMS_AND_CHAT_FAB.md`

---

## 1. Mission & Product Goals

Eliminate every real-world navigation, layout, stream-management, and chat-discoverability friction uncovered during live multi-repo Dashboard usage:

1. **Always Focus on "The Present" Across Every View:**
   - Fix the 5-hour ET vs. UTC timestamp comparison bug in recency ranking so newly carded/active epics immediately beat older completed epics.
   - Add **Auto-Follow Present** mode (`● Active Epic` when any card is claimed/`in_progress`, `Recent Epic` when idle) plus 1-click **`Latest #`** access so Auto-Refresh automatically snaps to a newly started or newly carded epic instead of staying pinned on an older epic.
   - Guard Progress Map against `0`-card epics mid-initialization while immediately surfacing them in Epics & Specs.
   - Reverse default `All Epics` ordering in **Subway Map**, **Completion Grid**, and **Gantt Timeline** so running and newest epics always render at the top, paired with a 1-click **`Jump to Now / Active`** viewport scroll control.
2. **Kanban Usability, `Recently Added` Column & Truncated Pills:**
   - Add a built-in virtual **`Recently Added`** column (default position #1 in `By Stream` mode; hideable and reorderable via the existing `Columns ▾` manager) so newly added cards and freshly scaffolded epics are immediately visible.
   - Fix overflowing Kanban/Watchlist/CRM pills (`.k-card .pill` truncation with `max-width: 100%; overflow: hidden; text-overflow: ellipsis;` + full text in `title="..."` tooltip).
3. **Custom Kanban Streams CRUD (Safe Create, Delete & Card Reassignment):**
   - Allow users in `--writable` mode to create custom streams (`+ New Stream`) and immediately add cards to them.
   - Strictly protect built-in/default streams from deletion (only hideable via `Columns ▾`).
   - Allow deleting empty custom streams cleanly; when a custom stream contains cards, require explicit confirmation offering: **(1) Reassign all cards to another stream** (atomic move/re-key with conflict-safe IDs, zero silent data loss), **(2) Remove stream from Dashboard config only (keep files on disk)**, or **(3) Cancel**.
4. **Discoverable, Zero-Occlusion Floating EOS Assistant FAB:**
   - Add a sleek bottom-right floating **EOS Chat** launcher button (`#chatFabBtn`) with guaranteed non-occlusion: bottom clearance padding + `scroll-padding-bottom` on scrollable containers, automatic hiding whenever `#chatDrawer` or any `<dialog open>` / modal is open, toast stack clearance above the FAB, and optional user hide preference in `localStorage`.

---

## 2. Sequenced Wave Structure & Card Dependency Graph

| Wave | Card ID | Owner Scope (Disjoint Where Parallel) | Key Dependencies |
| :--- | :--- | :--- | :--- |
| **Wave 1** | `S1-01` | Present-First Auto-Follow focus engine, ET/UTC epoch recency, `● Active` / `Recent` / `Latest #` controls & 7-tab audit (`framework/site_assets/app.js`, `styles.css`) | — |
| **Wave 1** | `S2-02` | Backend Custom Stream Create/Delete/Reassign API (`POST /api/stream/create`, `POST /api/stream/delete`) + AST HTTP-gate security (`framework/eos_site.py`, `framework/streams.py`, `framework/eos_config.py`) | — |
| **Wave 2** | `S1-02` | Progress Map Present-First `All Epics` ordering + 1-click `Jump to Now / Active` across Subway Map, Completion Grid & Gantt Timeline (`framework/site_assets/app.js`, `styles.css`) | `S1-01` |
| **Wave 2** | `S2-01` | Kanban virtual `Recently Added` column + global `.pill` / Watchlist overflow truncation & tooltips (`framework/site_assets/app.js`, `styles.css`) | `S1-01` |
| **Wave 2** | `S3-01` | Zero-Occlusion Floating EOS Assistant FAB + safe scroll clearance + modal auto-hide (`framework/site_assets/index.html`, `app.js`, `styles.css`) | — |
| **Wave 3** | `S2-03` | Kanban Custom Stream Manager UI (`+ New Stream` modal, Delete/Reassign confirmation dialog, default-stream hide guard) (`framework/site_assets/app.js`, `styles.css`) | `S2-01`, `S2-02` |
| **Wave 4** | `S4-01` | Regression tests (Python API + security + Node UI), Live Chrome `1440×900 @2x` Light/Dark QA, AST/Lean invariants, `v1.0.8` version/doc sync & ship gate | `S1-02`, `S2-03`, `S3-01` |

---

## 3. Non-Negotiable Engineering & Security Guardrails

1. **Zero new dependencies:** `framework/` and `modules/` remain strictly Python 3.10+ stdlib + `PyYAML`; Dashboard assets remain zero-CDN vanilla HTML/CSS/JS.
2. **Mandatory HTTP-gate AST invariant:** Every new `POST` route in `framework/eos_site.py` (`/api/stream/create`, `/api/stream/delete`) MUST pass `_check_host`, `_check_csrf`, `ctx.writable`, `multi_user` actor enforcement (`_resolve_local_actor`), strict `is_relative_to(repo_root)` path containment, and `scripts/check_eos_invariants.py`.
3. **Zero silent deletions:** Non-empty custom streams NEVER silently delete cards; built-in/default streams NEVER allow deletion (`HTTP 403`).
4. **Immutable Releases & Full Verification:** Bump cleanly to `EOS_VERSION = "1.0.8"` across all synced version surfaces, verify `python -m pytest -q`, `scripts/check_eos_invariants.py`, `scripts/export_eos_tables_to_lean.py --check`, `node --check framework/site_assets/app.js`, `epic.py doctor --no-global --strict`, `check-rules --strict`, `stale --strict`, and `validate --strict`.
