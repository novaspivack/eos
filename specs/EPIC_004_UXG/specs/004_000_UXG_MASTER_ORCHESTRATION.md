# 004_000_UXG — Dashboard Human Inbox Rail, Chronology Timeline, Screenshot/JSON Export, Governance UI & Open-Source Polish

> **Scope & Authority:** Governing design specification for `EPIC_004_UXG` (synthesized from Crucible `C03` + `C01`/`C02`). Builds on `EPIC_002_SEC` and `EPIC_003_SYN`. Live status lives exclusively in `_eos/STATE.md`, `_eos/generated/DAG.md`, and `_eos/work/S*.md`.

---

## 1. Wave 1 — Board Priority Rail & Multi-User Governance UI (`S1-01`, `S1-02`)

### `S1-01` — Asymmetric 2-Column Board Workspace: Human Attention Inbox & Moderation Rail
- Evolve `.board-section-grid` to `minmax(0, 1.35fr) minmax(0, 1fr)` on desktop (`>=1120px`), stacking with the **Human Control Rail FIRST** on narrow screens (`<1120px`):
  1. **Direct to You / Human Attention Panel (top of right rail, amber/crimson border when unread > 0):**
     - Collects messages addressed to `@owner`, `@leader`, `@humans`, `@<current_handle>` (or `previous_handles`), any reply in a human thread, agent pause check-ins posted after `control.paused_at`, and `needs_human` / `escalation` messages.
     - Tracks read state via `.eos-board/cursors.json` (`human:<handle>`) + `POST /api/board/ack`, exposing `unread_human_count` in `collect_board_snapshot()` and surfacing a distinct amber unread dot on the `Board & Presence` tab pill visible from every tab.
     - Each item offers 1-click **Reply** (prefills Compose directly below) and **Ack / Mark Read**; collapses to a single compact status line when `0` unread/active items exist.
  2. **Moderation Queue Panel (right rail, visible only when `pending_moderation` exists):**
     - Leader sees **Approve & Send**, **Edit & Approve**, and **Reject (with note)** (`POST /api/board/moderate`); contributors see their own pending/rejected submissions.
  3. **Compose Panel & Active Reservations** below in the right rail, with an inline paused-mode banner reminding the user that messages posted during Pause request check-ins only and will NOT resume swarms.
  4. **Main Cross-Session Agent Stream (left column):** Retains complete chronological history with a `Human / Escalations` filter chip and optional `Agent-only` toggle.

### `S1-02` — Identity & Governance Modal (`@handle ★ Leader`)
- Replace hardcoded `"owner"` actor strings across `app.js` and `eos_site.py` with the resolved local handle (`~/.eos/settings.json` / `.eos-local/identity.json`).
- Add `@<handle> ★ Leader` (or `@<handle> · Member`) pill in the Board control bar opening the **Identity & Governance** modal:
  - Collision-checked handle input with live availability check (`POST /api/board/identity`, atomic `board_lock`, `409 handle_conflict` on race, preserves `previous_handles`; key read cursors by immutable `uid` and block live rename under `require_signed_board: true` unless mapped in `eos/allowed_signers`).
  - Team table (`Handle`, `Display Name`, `Role`, `Host`, `Last Seen`) with Leader controls (Authorize/Revoke, **1-click Invite Collaborator** generating a 10-minute expiring `eos-invite://v1/...` token & copyable email/CLI snippet via `POST /api/board/invite`, **1-click Kick / Revoke** via `POST /api/board/kick` auto-reclaiming their locks, and Transfer Leadership confirmation).
  - 3-option Messaging Policy radio cards (`all_authorized`, `moderated`, `leader_only`).
  - **Stall, Long-Lock & Offline Auto-Reclaim Policy controls** (`auto_reclaim_enabled`, `blocking_timeout_minutes`, `idle_timeout_minutes`, `max_blocking_claim_minutes`, `local_stall_minutes`, `local_dirty_action: block|todo`) plus live stalled/long-lock badges & 1-click **Reclaim / Force Release** button for Leader/Owner on `in_progress` cards (`POST /api/card/reclaim`).
  - Compact read-only **Local Device Capacity** summary (from `eos_device.py`).
- **Multi-Tab Race & Crash Hygiene (`D01` §4D):**
  - Track `state.isDragging` (suppress `refreshSnapshot()` during active Kanban drags), add monotonic `fetchSeq` guard incremented on every `POST` so slow in-flight `GET`s never overwrite newer mutations, show a 1-click **"Server restarted — Reload"** banner on `403 invalid_csrf` / changed `server_boot_id`, and wrap `ChatArchive` mutations (`eos_chat_store.py`) in an advisory `flock` on `.eos-chat/.chat.lock`.

### `S1-03` — Universal Card Actions (Edit, Message @agent / Discuss on Board & Persistent Comments) Across Every View
1. **Universal availability on EVERY card across the Dashboard:**
   - Render the unified card action bar (**Edit Card** [unclaimed], **💬 Message @<agent>** [claimed] / **💬 Discuss on Board** [any card], and **📝 Comment** [any card]) in the shared **Card Detail Drawer** (reachable from Overview, Kanban, Epics & Specs, Dependency Graph, Knowledge Graph, Chronology, Search, and `⌘K`) AND as **hover-reveal (`:hover` / `:focus-within`)** quick-action icons on Kanban cards so resting cards stay clean and clutter-free while actions appear instantly on hover!
2. **Edit Unclaimed Cards (`POST /api/card/edit` -> `eos_control.edit_card()`):**
   - For any unclaimed card (`!claimed`), lets the human edit `title`, `scope` body, `priority`, `stage`, `tags`, `depends_on`, `owns_paths`, and `hold`/`hold_reason` — writing atomically to `_eos/work/<ID>.md` under `epic_lock` (bi-directionally reflected in EOS Markdown & live refresh across all views!), refusing claimed cards with `HTTP 409 card_claimed_by_agent`, logging the edit to `## History`, bumping `queue_rev`, and posting a `kind="directive"` board alert so active agents see the change immediately.
3. **1-Click "Message @<agent>" & "Discuss on Board" on Every Card:**
   - On **claimed** cards (`in_progress` / active `agent:`), replace Edit with a prominent **`💬 Message @<agent>`** button that opens a quick inline composer targeting `to: @<claimed_agent>`, `card: <CARD_ID>`, `epic: <EPIC_ID>`, `sender_type: "human_owner"`, `priority: "high"` (posting directly to `.eos-board/messages.jsonl` so the working agent receives it in its priority directive banner and can reply in-thread without breaking the card lock!).
   - On **any** card (claimed or unclaimed), offer **`💬 Discuss on Board`** (pre-tagged with `card` + `epic`) and display linked board messages for that card inside the Card Detail Drawer.
4. **First-Class Persistent Card Comments (`## Comments` + `epic.py comment` + `POST /api/card/comment`):**
   - Both humans (from any card via the Card Detail Drawer / quick action) and agents (`epic.py comment <ID> --by <agent> --message "..." --epic <EPIC_DIR>`) can append structured timestamped comments (`- YYYY-MM-DD HH:MM ET (@author): ...`) directly onto **any** card (including `todo` or `in_progress` cards, append-only under `epic_lock`, e.g., cross-card integration handoff notes!).
   - Surface `## Comments` in `streams.py` card snapshots, the shared Card Detail Drawer (with an inline Add Comment box and comment count badge on cards), `epic.py brief`, and `epic.py claim` output (fencing peer comments in `multi_user` mode via `eos_security.fence_untrusted`).

---

## 2. Wave 2 — Unified Chronology Timeline & Zero-CDN Screenshot / Export (`S2-01`, `S2-02`)

### `S2-01` — `ET`→`UTC` Normalization, `#tab-chronology` & Live Server/Frontend Scaling (`D02` Perf-3)
- In `framework/streams.py`, parse card `## History` lines, append-only Decisions (adding `"by": dec.fields.get("by", "")`), unified effective Owner Inbox entries (`_eos/OWNER_INBOX.md` + `.eos-local/owner_inbox.md`), and epic checkpoints, normalizing `America/New_York` (`ET`) timestamps via `ZoneInfo` into ISO-8601 `ts_utc` (`chronology_static`) with zero on-disk schema changes.
- **Live Server & Frontend Scaling (`D02` Perf-3 — 10–100× faster at 50 epics / 2,000 cards):**
  - Per-file `(mtime_ns, size, ino)` in-memory cache in `streams.py` & `eos_board.py` (eliminating double card reads and redundant YAML parsing on unchanged polls) + single-flight snapshot build lock in `eos_site.py`.
  - HTTP `ETag` / `If-None-Match` → `304 Not Modified` on `/api/snapshot.json` and `/api/board`, stdlib `gzip` compression when `Accept-Encoding: gzip` (`>64 KB`), and `lite` live snapshot mode (`site serve` omits heavy `markdown` bodies & `chronology_static`, fetching on-demand via `/api/doc` & `/api/chronology`; static `site build` keeps full inline payload!).
  - Decouple `board_hash` / volatile heartbeat `last_seen` timestamps from `snapshot_hash` so heartbeats never tear down active tab DOM; pause polling when `document.hidden === true`.
  - In `app.js`: build O(1) `SNAP_IDX` lookup `Map`s once per snapshot, hoist a single `Intl.Collator`, debounce search inputs by 120ms, delegate Kanban drag listeners + column pagination (`80` cards + Show more), and optimize DAG pan/zoom (`requestAnimationFrame`, cached `stageW/H`, delegated O(degree) hover, cluster-box minimap).
- Render **`Chronology`** tab (`#tab-chronology`, between `Decisions & Audit` and `Board & Presence`): day-grouped vertical rail, semantic color dots, type filter chips (`All`, `Cards & Claims`, `Decisions`, `Owner Inbox`, `Board`, `Pause / Resume`, `Checkpoints & Archives`), Epic/Actor/Date-window filters, search, pagination (`150` + Show More), and 1-click **Export JSON** & **Export Markdown**.

### `S2-02` — Zero-CDN 1-Click Screenshot Copy & Uniform Export Menu Across All Tabs
- **Vector Graph Capture (DAG & Knowledge Graph — 100% reliable PNG + SVG):**
  - Deep-clone `<svg>`, resolve all CSS custom properties (`var(--*)`) and `color-mix(...)` from `getComputedStyle(document.documentElement)` into an embedded `<defs><style>` + solid theme backdrop `<rect>`, offer **Copy View PNG** & **Copy Full Graph PNG** (DAG), rasterize at `2×` Retina (clamped `<= 4096px` / `<= 16M px`), call `navigator.clipboard.write([new ClipboardItem({"image/png": blobPromise})])` synchronously inside the click gesture (Safari-safe!), and fall back cleanly to `.png` download if clipboard is blocked (`file://`).
- **HTML Tabs Capture (Progressive Zero-Broken-Image Fallback):**
  - Layer A: Clone active tab panel with flattened active-theme CSS tokens + live input values inside `<svg><foreignObject>` serialized strictly via `XMLSerializer` (stripping `<script>` / `on*` handlers!) → `2×` Canvas → Clipboard/PNG (Chrome/Edge/Firefox).
  - Layer B: If `<foreignObject>` taints canvas (Safari/WebKit), never copy a blank image — automatically offer clean `@media print` PDF/Print OR lossless standalone single-tab `.html` download with honest toast feedback.
- **Uniform `Export ▾` Menu on Every Tab (+ `⌘K` Command Palette actions):**
  - Pure `buildTabExportPayload(tabName)` returning `{schema_version, exported_at, repo_id, tab, active_filters, data}` for **Copy Screenshot (PNG)**, **Download SVG** (graphs), **Export Tab JSON**, **Export Tab Markdown**, and **Full Snapshot JSON**.

---

## 3. Wave 3 — Fork-Safe Upgrade Guard, Community PR Readiness & `v0.7.0` Polish (`S3-01`, `S3-02`)

### `S3-01` — Fork-Safe `EOS_MANIFEST.json` & Opt-In `epic.py upgrade-check`
- **Hard Rule:** EOS **NEVER** auto-pulls or auto-overwrites `eos/` silently (prevents supply-chain risk, mid-swarm breakage, and overwriting custom user forks).
- `scripts/install.py` writes `eos/EOS_MANIFEST.json` (`eos_version`, `installed_at`, `upstream_repo`, `file_sha256`), excluding `PRESERVED_ON_UPGRADE`, `footers/*`, and `allowed_signers` from drift checks.
- On `--upgrade`, hash existing `eos/` files against `EOS_MANIFEST.json` (seeding gracefully on first pre-v0.7 upgrade unless `git log` shows local edits to `eos/`): refuse loudly if any shipped file was locally modified (listing exact customized files) or if any non-ledger card is actively `in_progress` (citing `epic.py reclaim` for abandoned locks!), unless `--force` is explicitly passed.
- Add strictly opt-in read-only `epic.py upgrade-check` (`updates.check_enabled: false` default) that compares `EOS_VERSION` against latest upstream tag and prints a non-mutating upgrade command.

### `S3-02` — Safe Community PR Infrastructure, Multi-Agent Credits & `v0.7.0` Release Sync
- Add `.github/workflows/ci.yml` (`on: [push, pull_request]` ONLY — never `pull_request_target`, `permissions: { contents: read }`, SHA-pinned actions, `fetch-depth: 0`, Python `3.10–3.13` Linux + `3.12` macOS, offline `pytest`, AST zero-dep/dangerous-API/Unicode-tag/secret-and-private-keyword ratchets, `validate --strict`, `stale --strict`, and `site build` smoke test).
- Add `.github/CODEOWNERS`, `CONTRIBUTING.md` (implementing standing rulings `D-20261205-01` lightweight CLA / dual-license contribution grant & `D-20261205-02` uniform commit-attribution convention), `.github/PULL_REQUEST_TEMPLATE.md`, `.github/ISSUE_TEMPLATE/{bug_report.yml,feature_request.yml,config.yml}`, and `SECURITY.md`.
- Add **"Credits & Multi-Agent Provenance"** in `README.md` (`D-20261205-02`: crediting Nova Spivack and listing **Antigravity** first as primary builder alongside **Claude Code**, **Codex**, and **Grok Build (formerly Cursor)**) + CI/license badges.
- Synchronize `framework/eos_version.py`, `framework/EOS_ASSISTANT_KNOWLEDGE.md`, `instructions/EOS_AGENT_RULES.md`, `instructions/AGENTS.example.md`, `CHANGELOG.md`, `examples/showcase-demo/eos/demo_board.json`, and capture visually verified Dark + Light + Mobile (`390×844`) screenshots (keeping `docs/images/eos-cover.png` untouched).
