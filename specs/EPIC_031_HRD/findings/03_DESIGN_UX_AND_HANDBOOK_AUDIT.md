# Design, UX, CLI & Handbook Self-Audit (`/eos-design` / `system-redesign-audit`)

- **Epic:** `EPIC_031_HRD` (`S1-03` — Pass 1 Discovery)
- **Methodology Dogfooded:** `/eos-design` (`docs/handbooks/RIGOROUS_DESIGN_METHODOLOGY_HANDBOOK.md` + `framework/eos_templates/blueprints/system-redesign-audit.yaml`)
- **Mode Classification:** `redesign_audit` + `visual_ui` + `product_workflow` (`>= 30 LOC` multi-surface audit)
- **Cold Independent Critics:**
  1. **Critic 1 — Principal UI/UX & Workflow Designer** (visual hierarchy, progressive disclosure, state fidelity, mobile `<720px`, RTL `ar`/`he`, 14-language localization, CLI information architecture)
  2. **Critic 2 — First-Time Clueless User / Operator** (cold-eye clarity, jargon friction, dead ends, surprising defaults, unactionable errors)
- **Target Remediation Cards:** `S2-03` (Dashboard UI, Hybrid Chat, CLI & i18n) and `S2-04` (Handbooks, Assistant Knowledge & YAML Templates/Blueprints)

---

## Executive Summary

EOS has an extraordinarily capable backend and an impressive zero-dependency frontend (`framework/site_assets/app.js` at 22,440 lines, `styles.css` at 7,784 lines, 14-language `i18n` with 2,090 keys/locale, 40 domain handbooks, 14 loop blueprints, 23 card templates, 9 mandate presets). However, rapid feature accretion from `v1.0` through `v1.9.0` has left **real UX fractures, half-wired Policy Studio controls, inconsistent naming between CLI and slash commands, localization gaps, and stale handbook/template counts**:

- **Highest-severity UI defects (`P0`/`P1`):**
  1. **`state.policyStudioSim` dead state (`app.js:19147-19155`):** Clicking **"Run Policy Lint & Simulate"** (`#govRunLintSimBtn`) calls `/api/.../governance/policy-studio` (`mode: "simulate"`), stores `state.policyStudioSim`, and re-renders `renderGovernanceStudioHtml()`, which **never renders `state.policyStudioSim` anywhere** — giving the user zero feedback.
  2. **Policy Studio Chat Mode silently ignores user prompts (`app.js:18729-18756`, `eos_site.py:2960-2984`):** Typing natural-language requests into the **Policy Studio** chat mode sends `prompt: clean`, which `_run_policy_studio_action(mode="wizard")` ignores completely, always echoing the static YAML of the 3-choice buttons.
  3. **Policy Studio transient input loss + duplicate/misleading button (`app.js:16191-16276, 19089-19146`):** Changing `#govDailyCapInput`, `#govAllTemplatesSel`, or dials inside `<details id="govAdvancedDetails">` and then clicking any 3-choice preset/safety/tier button triggers full `renderAudit()` DOM replacement, **discarding edits and collapsing `<details>`**. Meanwhile `#govSaveGuidelinesBtn` ("Save Guidelines") sits under the immutable Constitution with no guidelines editor and executes the exact same setup payload as `#govActivateSetupBtn`.
  4. **Settings Provider & Key-Badge staleness (`app.js:18059-18325`):** Switching `#settingsProviderSelect` from `local` to `openai`/`anthropic`/`gemini` updates the inputs, **but leaves `#settingsKeyBadge` frozen on the previously saved provider's status** (e.g., still displaying `"No API key required"` until after Save + reopen).
  5. **Hardcoded English leaks & incomplete European translations (`app.js`, `eos_chat_store.py`, `i18n/*.json`):** `10` hardcoded HTML attributes in `app.js` (including `#govRollbackReasonInput` at `app.js:16086` and `#settingsKeyEnvInput` at `app.js:18082`), hardcoded `"Article "` + English fallback articles (`app.js:16147-16153, 16262`), unlocalized `PROVIDER_CATALOG` `notes` (`eos_chat_store.py:56-133`), raw English `boardComposeKind` options (`app.js:11883`), plus `82` identical-to-English strings (`>3` chars) in `de.json`, `51` in `pt.json`, `42` in `es.json`, etc.
  6. **CLI discoverability & naming traps (`epic.py`):** `eos govern` does not exist (despite `/eos-govern` slash command), `epic.py --help` dumps 75+ ungrouped commands, `epic.py init` mixes repo onboarding with legacy epic bootstrap (`--epic --id --title`), `epic.py site --help` still calls the Dashboard `"read-only"` (`epic.py:13655`), and `eos init` omits a `"Next: launch writable Dashboard"` command in non-trial mode (`eos_init.py:1635-1673`).
  7. **Handbook & Template drift:** `TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md:48,95,107` lists `20` templates and `13` blueprints (actually `23` and `14`, missing `decision-gate`, `knowledge-card`, `knowledge-flag`, `knowledge-curator-loop`) and describes a `refactor` step absent from `system-redesign-audit.yaml`; `11` foundational handbooks are missing from `framework/EOS_ASSISTANT_KNOWLEDGE.md` (invisible to `$0` Chat Assistant retrieval); `13` handbooks lack a `## Related Documentation` section; `autoresearch-run.yaml`, `lean-audit.yaml`, and `lean-sorry-fill.yaml` omit `required_modules`.

---

## Critic 1: Principal UI/UX & Workflow Designer Audit

### 1.1 Dashboard & Hybrid Chat Architecture (`framework/site_assets/`, `framework/eos_site.py`, `framework/eos_control.py`)

#### A. Information Architecture, Zero-Tax Defaults & Topbar Density
- **Topbar control overload (`index.html:113-179`):** `.topbar-controls` renders up to **14 controls** across two groups (`Portfolio` select + button, `Search`, `⌘K`, `Recall`, `Autopilot` pill, `+ Quick Add`, `Attention`, `Export ▾`, `🔔 Alerts`, `EOS Chat`, `Settings`, `Auto-Refresh`, `Refresh`, `System/Light/Dark`), above a 6-tab bar + `Modules ▾` + `Collapse All` + `Pop Out`. Even when `Autopilot` and `Portfolio` are hidden via Zero-Tax defaults, `Search` + `⌘K` + `Recall` + `+ Quick Add` + `Attention` + `Export ▾` + `Alerts` + `EOS Chat` + `Settings` + `Auto-Refresh` + `Refresh` + `Theme` crowd desktop viewports (`@media (max-width: 1240px)` in `styles.css:4695` already has to shrink `.search-box` to `140–180px`) and wrap into 3–4 rows on mobile.
- **Zero-Tax partial leak in `Audit & Rules` (`app.js:16369-16375`):** When `!isGovernanceOptedIn()`, `renderAudit()` still surfaces the segmented toggle `Audit & Rules | Autopilot & Policy (Off)` at the top of the tab. Clicking `Autopilot & Policy (Off)` renders the entire 4-panel Policy Studio + Proposals + Open Decisions + Flight Recorder (`renderGovernanceStudioHtml()`). For a Zero-Tax solo repo, replacing that full studio with a compact opt-in card (with a single `"Enable Policy Studio"` CTA) until opted-in would keep the default clean while preserving discoverability.
- **Zero onboarding panel on Overview (`app.js:13018-13515`):** A freshly initialized repo (`EPIC_000_EOS` or `EPIC_001_XRY`) lands on the same 6-KPI + 6-Stream + Radar + Ready + Awaiting + Decisions layout as a 50-epic mature repo, with no contextual starter checklist or "read-only vs `--writable`" banner explaining why `+ Quick Add` is missing when run via `epic.py site serve` without `--writable` (`eos_site.py:1257`, `app.js:5519`).

#### B. Policy Studio, Flight Recorder & `[Disagree & Roll Back]` (`app.js:16026-16353`, `19083-19219`, `eos_site.py:2951-3036`)
1. **Dead simulation result (`app.js:19147-19156` vs `16271-16276`):** `#govRunLintSimBtn` calls `POST /api/.../governance/policy-studio` (`mode: "simulate"`), stores `state.policyStudioSim = data.simulation`, and calls `renderAudit()`. However, `renderGovernanceStudioHtml()` only reads `state.policyStudioLint` (`app.js:16166`) and **never renders `state.policyStudioSim`**. Clicking "Run Policy Lint & Simulate" visibly updates nothing unless lint errors happen to change.
2. **Policy Studio Chat Mode is a non-functional facade (`app.js:18729-18756`, `eos_site.py:2960-2984`):** Switching the chat drawer to `Policy Studio` (`#chatModePolicyBtn`) shows placeholder `chat.policy_studio_prompt_placeholder` and posts `{ mode: "wizard", answers: {...}, prompt: clean }`. In `eos_site.py:2960-2984`, `mode == "wizard"` **never reads `body.get("prompt")`** — it deterministically dumps `tpl` derived solely from the 3 UI buttons. A user typing `"Lower daily cap to $10"` gets the old `$25` YAML echoed back with zero explanation.
3. **Volatile form state on 3-Choice clicks (`app.js:16187-16227, 19089-19106`):** `#govDailyCapInput` (`16212`), `#govAllTemplatesSel` (`16198`), and the 4 dials inside `<details id="govAdvancedDetails">` (`16234-16246`) have **no `input`/`change` state sync**. Clicking any `data-gov-preset`, `data-gov-safety`, or `data-gov-tier` button triggers `renderAudit()`, destroying the DOM and silently resetting the user's typed cap, selected template, dial edits, and `<details>` open state.
4. **Misleading `#govSaveGuidelinesBtn` (`app.js:16268, 19112`):** Under `Default EOS AI Constitution (Articles I–V)` (which are immutable!), `#govSaveGuidelinesBtn` ("Save Guidelines") triggers the exact same `RUNTIME.governance_setup_api` handler as `#govActivateSetupBtn` ("Activate Governance Policy"), while the 4 dials immediately above (`16232-16247`) have no dedicated save affordance.
5. **Naming collision — two different "Governance" surfaces (`app.js:10330` vs `16127`):** `openGovernanceModal()` (`app.js:10330`) is actually the **Team Identity, Invites, Trust & Sandbox** modal (`👥 Team & Trust`), while `renderGovernanceStudioHtml()` (`app.js:16127`) is **Autopilot & Policy Studio**. Even `Settings` (`app.js:18146-18149`) mixes both buttons in one box (`Open Team & Trust` vs `Open Policy Setup`).
6. **Flight Recorder usability (`app.js:16330-16351`):** Hard-capped to `flightEvents.slice(0, 40)` with no "Show more" / count indicator when `>40`, no event-type filter chips, no timestamp rendered on each row (only `ev.event_type`, `ev.decision_id`, `ev.policy_version_label`, `ev.summary`), and raw snake_case `ev.event_type` strings (`decision_rolled_back`, `policy_activated`).
7. **`[Disagree & Roll Back]` modal (`app.js:16050-16125`):** Good two-step preview + `IRREVERSIBLE_EXTERNAL` alert banner, **but** (a) `#govRollbackReasonInput` (`16086`) uses a hardcoded English `placeholder`, (b) `affectedCards` and `affectedDecisions` render raw ID pills without card titles/statuses, and (c) the decision's original title/rationale is omitted from the modal header/body, forcing the user to remember what `DEC-042` decided.

#### C. Settings Modal & Hybrid Chat UX (`app.js:18008-18373, 18540-18798`, `eos_chat_store.py:46-135`, `eos_control.py:5347-5657`)
1. **Stale `#settingsKeyBadge` on provider switch (`app.js:18084-18092, 18284-18296`):** `syncProviderMeta(applyDefaults)` updates `hintEl`, `detectRow`, `modelInput`, `baseInput`, and `keyInput` when `#settingsProviderSelect` changes, **but never updates `#settingsKeyBadge`**. Switching from `local` to `openai` leaves `"No API key required"` visible until after saving and reopening Settings.
2. **Unlocalized provider notes & hardcoded placeholders (`app.js:18078, 18082, 18287`, `eos_chat_store.py:56-133`):** `spec.notes` and `p.label` come verbatim in English from Python `PROVIDER_CATALOG`, and `base_url` / `api_key_env` placeholders are hardcoded English in `app.js`.
3. **Env-var-name vs raw-key confusion (`app.js:18081-18083`, `eos_chat_store.py:272-276`):** Asking a user for an "API Key Env Var" (`OPENAI_API_KEY`) is great for zero-leak security, *but* first-time users routinely paste `sk-...` directly into that field and only discover the mistake after submitting (getting a 400 error). A live client-side format hint when a secret-like prefix (`sk-`, `AIza`, `ghp_`) is typed would prevent frustration.
4. **Chat drawer vs Settings discoverability (`index.html:230-237`, `app.js:18576-18585`):** Opening `EOS Chat` shows subtitle `Built-In Commands Only ($0, No AI)`. Users frequently expect natural-language AI answers from a drawer titled `"EOS Assistant"` and only discover `/help` or Ollama/API configuration after getting deterministic keyword fallback replies (`_local_grounded_chat`).

#### D. Dirty Worktree Diff Drawer, `#epic` Factory Rooms, Recall Drawer & Portfolio Switcher
- **Dirty Worktree Diff Drawer (`app.js:2973-3190, 3537-3555`):** Well-structured DOM builder (`dir="ltr"` on paths/diffs, redaction banner, copyable CLI hints, two-step Unblock confirmation). **Gap:** For multi-file dirty diffs, all files concatenate into one scrolling `#inspDirtyDiffBody` block without per-file collapse toggles or jump links; also `shouldShowDirtyDiffPanel` (`2951-2964`) hides the panel if a card's worktree was cleaned even if `reclaim_snapshot` exists unless `reclaimed stalled dirty card` matches `it.markdown`.
- **`#epic` Factory Rooms (`app.js:11851-11910, 21666-21763`):** Room channel chips (`#all`, `#EPIC_...`), clickable inline card badges, and `@agent` quick-mention chips work cleanly. **Gaps:**
  - `boardComposeKind` (`app.js:11882-11885`) renders raw English lowercase keys (`note`, `handoff`, `question`, `answer`, `proposal`, `debug`, `warning`, `request`, `reservation`, `directive`, `escalation`) with no i18n labels or descriptions of which kinds trigger Attention alerts (`ACTIONABLE_BOARD_KINDS` vs `INFO_BOARD_KINDS`).
  - Switching rooms (`state.roomChannel`) does not auto-sync `#boardComposeTo` or clearly indicate in the message list header which `#epic` room you are currently posting into until you scroll down to the compose panel (`#boardRoomChannelNote`).
- **Recall Drawer (`index.html:256-283`, `app.js:21363-21537`):**
  - Exposes CLI flag `--no-decay` directly in the UI label (`recall.no_decay_label`: `"Ignore recency decay (--no-decay)"`, `index.html:278`).
  - Always renders all 5 group cards (`shipped`, `active`, `waiting`, `standing_decisions`, `rejected_negative_memory`) even when a group has `0` hits (`app.js:21484-21520`), creating 5 stacked headers to scroll past before seeing 2-hop bridges.
  - Displays raw float `h.score.toFixed(3)` (`app.js:21510`) with no tooltip or human label (`BM25 + Graph`).
- **Portfolio Switcher (`index.html:115-118`, `app.js:5345-5483`):**
  - Topbar renders *both* `#portfolioRepoSelect` (`<select>`) and `#portfolioDrawerBtn` (`Portfolio N`) side-by-side (`index.html:116-117`), crowding narrow viewports.
  - `navigateToRepo(slug)` (`app.js:5338-5343`) executes `window.location.assign('/?repo=...')`, doing a full page reload and losing open drawer/filter context.

#### E. RTL (`ar`/`he`), Mobile `<720px`, and 14-Language i18n Audit
1. **RTL (`ar`, `he`) CSS gaps (`styles.css`):**
   - `112` classes have explicit `[dir="rtl"]` overrides, and v1.9.0 sections properly use CSS logical properties (`padding-inline`, `margin-block`, `border-inline-start`, `text-align: start`).
   - **8 physical `text-align: left` rules lack `[dir="rtl"]` or `dir="ltr"` isolation (`styles.css:2600, 5220, 5949, 6163, 6328, 6337, 6350, 6722`):** `.path-chip`, `.proof-cmd-row`, `.wt-sha-code`, `.finops-model-name`, `.finops-cli-snippet`, `.finops-share-preview`, and `.recall-bridge-line`. In RTL mode, prose/labels inside `.finops-share-preview` and `.path-chip` force left-alignment against right-aligned containers (`.recall-bridge-line` sets `dir="ltr"` in JS at `app.js:21532`, but `.path-chip` and `.finops-*` do not consistently isolate mixed-script text).
   - **Hardcoded directional arrows in JS (`app.js:14186-14187`, `14109-14110`, `11542`):** Kanban column move buttons (`←` / `→` in `app.js:14186-14187`) do get CSS transform-flipped in `[dir="rtl"]` (`styles.css:5300`), whereas board `from → to` (`app.js:11542`) and `graphs.kg_sort_alpha` (`Name (A → Z)`) use literal `→` without RTL flip.
2. **Mobile `<720px` (`390×844`) responsive gaps (`styles.css`):**
   - **`.chat-drawer` (`styles.css:1147-1161`):** Has NO `@media (max-width: 720px)` override! `top: 66px; right: 18px; bottom: 18px; width: min(440px, calc(100vw - 32px))` floats awkwardly over the wrapped multi-line `.topbar` (`~160-190px` tall on `390px` screens) instead of docking cleanly (`inset: 0` or full-height sheet).
   - **`.chat-header` (`index.html:228-238`):** Places title/subtitle + 4 buttons (`History`, `New Chat`, `Model`, `Close`) in one non-wrapping flex row; in verbose languages (`de`, `es`, `hi`) on `390px`, the title/subtitle column collapses to `<60px`.
   - **Inline `width` on `.kanban-col` (`app.js:14172` vs `styles.css:4001`):** Desktop column resize saves `style="width: 600px"` in `localStorage`. On mobile (`@media (max-width: 640px)`), `.kanban-col { flex: 0 0 88vw; }` can be overridden by inline `width` unless `max-width: 92vw !important` (or ignoring saved width on narrow viewports) is enforced.
   - **Inspector action bar crowding (`app.js:3406-3455`):** An unclaimed card in writable mode renders up to **13 buttons** at equal priority in one wrap row (`Edit`, `Discuss`, `Comment`, `Prioritize`, `Hold`, `Follow-on`, `Queue Note`, `Move Private`, `Archive`, `Trash`, `Open Epic`, `View DAG`, `Report Bug`, `Copy Path`), pushing the card markdown content far below the fold on `390×844`.
3. **14-Language i18n Quality Audit (`framework/site_assets/i18n/*.json` + `app.js`):**
   - **Structural parity:** All 13 translated locales have exact `2,090 / 2,090` key parity (`0` missing, `0` extra) and `0` `{placeholder}` mismatches against `en.json`. `ar.json`, `he.json`, `hi.json`, `ja.json`, `ko.json`, `zh.json`, `zh-TW.json` have near-100% native translation coverage (only 1–3 template/brand strings >15 chars identical to English).
   - **Hardcoded English in `app.js` (violates Dashboard All-Language Localization Rule):**
     - `10` static attributes in `app.js`: `app.js:2803` (`'frontend, bug'`), `2808` (`'S1-01, S1-02'`), `2811` (`'framework/site_assets/app.js'`), `4193` (`'S1, S2, BUG, …'`), `4219` (`'bug, ux, security'`), `7694` (`'EOS Live Progress Map'`), `10130` (`'e.g. EPIC_001_LAB'`), `10510` (`'e.g. octocat'`), `16086` (`'Explain why you disagree and are rolling back…'`), `18082` (`'e.g. OPENROUTER_API_KEY, ...'`).
     - Hardcoded `"Article "` & fallback English `articles` titles (`app.js:16147-16153, 16262`).
     - Hardcoded `"external"` fallback in Rollback modal (`app.js:16066`).
     - Unlocalized `PROVIDER_CATALOG` `notes`/`label` (`eos_chat_store.py:49-133`) and raw English `boardComposeKind` select labels (`app.js:11883`).
   - **Untranslated English strings inside European locale JSONs (`>3` chars identical to `en.json`):** `de.json` has `82` identical strings (e.g., `board.cb_ok: "Circuit Breaker OK"`, `alerts.sentinel_title`, `autopilot.budget_spent_cap`, `worktree.split_brain_badge`, `tabs.epics`, `tabs.kanban`), `pt.json` has `51`, `es.json` has `42`, `nl.json` has `40+`, `fr.json` and `it.json` have `30+`. While some terms (`Kanban`, `FinOps`, `PID / PGID`) are valid loanwords, strings like `"Circuit Breaker OK"`, `"All Epics"`, `"Offline"`, `"Online"`, `"Worktree / Branch"`, `"Details"`, `"Owner"`, `"Pause"` should be translated cleanly.

---

## Critic 2: First-Time Clueless User / Operator Audit

Imagine an engineer opening EOS for the very first time: *"I heard EOS coordinates AI coding agents. I ran `eos init` and opened the Dashboard. Now I'm confused."*

### 2.1 Top Dashboard & Chat Confusion Points
1. **"Why can't I click `+ Quick Add` or edit anything?" (`eos_site.py:1257`, `epic.py:13671`, `app.js:5519`):** Running `python3 eos/epic.py site serve` (without `--writable`) starts a read-only server that **silently hides** `+ Quick Add`, hides Policy Studio write controls, and turns card inspectors into `"Read-only"` pills — without a clear top banner saying *"Running in read-only mode — restart with `--writable` to edit or add cards."*
2. **"I opened EOS Chat and asked a question — why is it acting like a dumb grep?" (`eos_chat_store.py:48-56`, `index.html:139, 230`):** The topbar and floating FAB call it **"EOS Chat"** / **"EOS Assistant"**, so the user expects an AI. Out of the box, it runs `"Built-In Commands Only ($0, No AI)"`, and the Settings `provider` is tucked behind `Model` / `Settings`. Even when they switch to `OpenAI` in Settings, `#settingsKeyBadge` still says `"No API key required"` until they save (`app.js:18084-18092`), and they have to know how to export `OPENAI_API_KEY` in their shell before launching `epic.py site serve`.
3. **"What on earth do these words mean?" (`en.json` jargon audit):**
   - `Split-Brain _eos/` (`worktree.split_brain_badge`) — sounds alarming; user doesn't know it means *"two worktrees have different copies of `_eos/`"*
   - `Negative Memory` (`recall.group_rejected_negative_memory`, `rewind.attempts_panel_title`) — opaque; `"Failed Attempts (Do Not Repeat)"` is instantly clear
   - `Arbiter Cascade Limit` (`gov.dial_arbiter_cascade`), `Default Override TTL (sec)` (`gov.dial_override_ttl`), `Policy v{epoch} · synced` (`gov.policy_sync_badge`), `Trial in Shadow Mode` (`gov.prop_trial_shadow`), `Ignore recency decay (--no-decay)` (`recall.no_decay_label`) — exposes internal architecture terms and raw CLI flags instead of plain-English descriptions with `title` help tooltips
   - `Skeptic Checks` (`board.orch_recent_skeptic`) — user has no idea "Skeptic" means automated QA / Cross-Model Reviewer.
4. **"Why are there TWO different Governance / Policy screens?" (`app.js:10330` vs `16127`, `18146-18149`):** `Board -> Identity Pill / Team Invites` opens `Team Governance & Trust` (`openGovernanceModal`), whereas `Audit & Rules -> Autopilot & Policy` opens `Policy Studio & Flight Recorder`. A newcomer looking for "Governance" lands on the wrong one 50% of the time.
5. **"I clicked `Run Policy Lint & Simulate` and nothing happened!" (`app.js:19147-19156`):** Literally zero simulation output appears (`state.policyStudioSim` is never rendered).

### 2.2 CLI & Onboarding Ergonomics (`epic.py`, `eos_init.py`, `eos_top.py`, `eos_replay.py`, `eos_bakeoff.py`, `eos_email_cos.py`)

| Command / Surface | Exact Location | First-Time User Friction / Defect | Severity |
| :--- | :--- | :--- | :---: |
| **`eos govern` missing** | `epic.py:13131-14675` | Handbooks & slash commands teach `/eos-govern`, but typing `eos govern` or `epic.py govern` fails with `invalid choice: 'govern'` and dumps all 75 subcommands in one wall (`epic.py:14474` uses `mandate`, `14540` uses `decide`). Add a `govern` alias/dispatcher or helpful hint! | **P1** |
| **`epic.py --help` wall of 75 commands** | `epic.py:13131-14675` | Prints 75 ungrouped subcommands in `{init,init-epic,onboard,xray,...}` — overwhelming for new users. Should group or highlight top 8 daily commands (`init`, `ready`, `claim`, `verify`, `release`, `checkpoint`, `site`, `top`, `doctor`) vs advanced/admin commands. | **P1** |
| **`epic.py init` dual-mode collision** | `epic.py:13131-13148, 14718-14737` | Four overlapping commands (`init`, `init-epic`, `onboard`, `xray`). `epic.py init` mixes repo onboarding flags (`--dry-run`, `--trial`, `--scan-todos`, `--port`) with legacy epic-creation flags (`--epic`, `--id`, `--title`, `--light`). Passing `epic.py init --epic specs/EPIC_001` without `--id` errors with `"legacy epic bootstrap requires --id, --title"`. | **P1** |
| **`eos init` next-steps gap** | `eos_init.py:1635-1673` | `format_init_summary()` prints `IDEs detected`, `Rule targets`, `Rule lint`, `Starter epic`, `README badge`, **but omits a "Next 3 Steps" guide** (and omits the `epic.py site serve --writable` command unless `--trial` was passed, line `1672`)! | **P1** |
| **`epic.py site` stale help text** | `epic.py:13655` | Still reads `"build or serve the read-only HTML EOS Dashboard & Site"` even though `site serve --writable` is the full interactive Control Plane (`13671`). | **P2** |
| **`eos service` macOS-only & sparse** | `epic.py:14656-14666, 18524-18548`, `eos_email_cos.py:1646-1723` | `eos service` only has `install-launchd`, lacks `status`/`uninstall`/`logs`, and `install_launchd_services()` doesn't check `sys.platform == "darwin"` or warn cleanly on Linux/Windows (queued for `S2-07` cross-platform service support). | **P1** |
| **`eos knowledge` vs `knowledge.py`** | `epic.py:14588-14609`, `framework/knowledge.py:133-143` | `epic.py knowledge` (`check`, `impact`, `flag`) is Knowledge Factory `KFL-*` curation, whereas `framework/knowledge.py` is a separate CLI (`inventory`, `query`, `impact`, `validate`). Naming overlap confuses operators and agents. | **P2** |
| **`eos top` in empty/non-EOS repo** | `eos_top.py`, `epic.py:16943-16999` | Let's ensure `eos top` shows an explicit actionable onboarding banner (`Run eos init first`) instead of an empty grid when no `_eos/` epics exist. | **P2** |
| **`eos bakeoff` vs `eos replay` discoverability** | `epic.py:13151, 14330`, `eos_bakeoff.py` | `bakeoff` requires `--stack-a` / `--stack-b` DSL strings (`provider:model:effort`), which has steep syntax for beginners; `bakeoff --help` / examples should show exact copyable presets. `replay --epic` accepts either path or ID (`epic.py:14772-14780`), which is helpful, though empty repos need a crisp message. | **P2** |
| **Plain `Exception` fallback in `epic.py`** | `epic.py:19329-19376` | Catches named EOS exceptions cleanly (`ERROR: ...`), **but** any unexpected `ValueError`/`KeyError`/`OSError` (e.g., malformed YAML or bad CLI flag combo) prints a raw Python traceback unless wrapped in `EosError`. | **P2** |

---

## Critic Tension Synthesis (Design Contract for `S2-03` & `S2-04`)

| Tension | Principal Designer Position | Clueless User Position | Synthesized Design Rule |
| :--- | :--- | :--- | :--- |
| **Zero-Tax vs Discoverability** | Keep unopted-in repos free of governance banners, dials, and chat mode bars. | Needs to know Policy Studio & Writable mode exist without reading 40 handbooks. | Keep unopted-in `Audit & Rules` clean with **one compact opt-in banner** (not the full 4-panel Studio), and show a dismissible **"Read-Only Mode — pass `--writable`"** bar when served without `--writable`. |
| **Provider-Agnostic Security vs Onboarding** | Never store raw API keys in `.eos-chat/settings.json`; store env var name only. | Pastes `sk-...` into `api_key_env` and gets confused when it fails on Submit. | Keep env-var-only storage, add instant **live `#settingsKeyBadge` updates on dropdown/input change** + inline warning if a raw key prefix is pasted + plain-English label `"Built-In Search & Commands ($0, No AI)"`. |
| **Technical Precision vs Plain English** | `CAS`, `TTL`, `TOCTOU`, `epoch`, `Negative Memory`, `PPR`, `--no-decay` are exact mechanics. | Jargon blocks comprehension on first visit. | Use **plain-English primary labels** (`Failed Attempts`, `Override Expiry (sec)`, `Include older items`, `Policy v{epoch}`) with technical terms/flags only in secondary `title` tooltips. |
| **CLI Power vs Simplicity** | 75 commands give surgical scriptability (`mandate`, `decide`, `intake`, `worktree`, `rewind`). | Overwhelmed by flat `--help` and missing `eos govern`. | Keep all 75 subcommands backward-compatible, **group `epic.py --help` epilog by workflow**, add `govern` alias/router to `mandate`+`decide` help, and print a 3-step guide at the end of `eos init`. |

---

## Self-Audit Scorecard: ALL 40 Handbooks (`docs/handbooks/*.md`)

Audited every file in `docs/handbooks/` (`40` handbooks + `README.md`) for **Clarity**, **Actionability (copyable commands & tables)**, **Cross-Links (`Related Documentation` + `EOS_ASSISTANT_KNOWLEDGE.md` coverage)**, and **Freshness/Accuracy**.

### Summary Metrics Observed Across All 40 Handbooks
- **Broken relative file links:** `0` across all 41 files (excellent link hygiene!).
- **Missing `framework/*.py` / `modules/**/*.py` paths:** `0` across all 40 handbooks.
- **Missing from `docs/handbooks/README.md`:** `0` (all 40 are listed!).
- **Missing from `framework/EOS_ASSISTANT_KNOWLEDGE.md`:** **`11` foundational handbooks** are completely absent from `EOS_ASSISTANT_KNOWLEDGE.md`, meaning the `$0` local EOS Chat Assistant cannot surface links to them!
- **Missing `## Related Documentation` footer:** **`13` handbooks** lack a `Related` section.
- **Stale counts / inaccurate descriptions found:**
  - `TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md:48,95,107` — says `"All 20 Built-In Card Templates"` (actually **23**; missing `decision-gate`, `knowledge-card`, `knowledge-flag`) and `"All 13 Built-In Loop Blueprints"` (actually **14**; missing `knowledge-curator-loop`), and line `107` says `system-redesign-audit` runs `design-multi-critic -> refactor -> design-visual-review` whereas the real YAML (`system-redesign-audit.yaml`) runs `cold_critics -> cross_seam -> visual_review -> remediation_plan -> signoff` (read-only audit, no `refactor` card!).
  - `HOT_PATH_PROFILING_AND_SPEEDUP_HANDBOOK.md:100` — says `"all 20 templates and 13 loop blueprints"` (stale: should be `23` and `14`).
  - `RIGOROUS_DESIGN_METHODOLOGY_HANDBOOK.md:3` — says `"EOS's 13th native slash command"` (stale: `README.md:172` and `IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md` now ship `14` native `/eos*` slash commands including `/eos-govern`).
  - `AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md:25` — cites `/eos-govern` and `epic.py mandate`, without noting `eos decide` is separate and `eos govern` does not exist yet.
  - `POWER_WORKFLOWS_HANDBOOK.md:1` — scoped to `(`v1.5.0`)` with `0` summary tables (could cross-link `v1.6–v1.9` power additions or clarify scope).
  - `SRE_AND_INCIDENT_OPS_HANDBOOK.md:100`, `HOT_PATH_PROFILING_AND_SPEEDUP_HANDBOOK.md:104`, `RIGOROUS_DESIGN_METHODOLOGY_HANDBOOK.md:104`, `KNOWLEDGE_FACTORY_HANDBOOK.md:118`, `RELEASES_AND_POSTMORTEMS_HANDBOOK.md:133` — the 5 thinnest handbooks (`100–133` lines, `1–4` code blocks), missing concrete JSON/output examples, troubleshooting tables, or Dashboard inspection steps.

### Complete 40-Handbook Scorecard

| # | Handbook (`docs/handbooks/...`) | Lines | Code | Tbls | Related Sec | In `EOS_ASSISTANT_KNOWLEDGE` | Grade | Key Finding / Fix Needed (`S2-04`) |
| :-: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| 1 | `ADOPTING_EXISTING_REPO_HANDBOOK.md` | 321 | 9 | 26 | No | **No** | **B** | Add `## Related Documentation` + index in `EOS_ASSISTANT_KNOWLEDGE.md` |
| 2 | `AUTONOMOUS_BOT_FLEET_COMPANY_OPS_HANDBOOK.md` | 310 | 7 | 28 | Yes | Yes | **A** | Strong, concrete fleet & CI patterns |
| 3 | `AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md` | 262 | 8 | 37 | Yes | Yes | **A-** | Clarify `mandate` + `decide` CLI vs `/eos-govern` (`line 25`); add `Policy Studio` Dashboard walkthrough |
| 4 | `AUTOPILOT_REFLEX_AND_ACP_HANDBOOK.md` | 231 | 7 | 33 | No | Yes | **B+** | Add `## Related Documentation`; cross-link `v1.9.0` Autopilot v2 (`3A–3D`) clearly |
| 5 | `CHIEF_OF_STAFF_MCP_HANDBOOK.md` | 397 | 14 | 93 | No | **No** | **B+** | **Critical missing index in `EOS_ASSISTANT_KNOWLEDGE.md`**; add `## Related Documentation` |
| 6 | `CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md` | 274 | 6 | 33 | No | **No** | **B** | Add `## Related Documentation` + index in `EOS_ASSISTANT_KNOWLEDGE.md` |
| 7 | `COMMUNITY_SUPPORT_CONTROL_PLANE_HANDBOOK.md` | 174 | 5 | 12 | Yes | Yes | **B+** | Solid `v1.9.0` coverage; add `launchd` non-macOS caveat & example `reply-draft` JSON output |
| 8 | `COMMUNITY_SWARM_PORTAL_HANDBOOK.md` | 408 | 14 | 19 | No | Yes | **A-** | Add `## Related Documentation` |
| 9 | `CRM_OUTREACH_AND_OPS_HANDBOOK.md` | 472 | 15 | 39 | Yes | Yes | **A** | Thorough; minor formatting polish (has raw template-like subheadings near bottom) |
| 10 | `CROSS_MODEL_VERIFICATION_AND_SKEPTIC_HANDBOOK.md` | 270 | 8 | 38 | Yes | Yes | **A** | Clear beginner-friendly walkthrough |
| 11 | `CUSTOM_MODULES_DEVELOPMENT_HANDBOOK.md` | 204 | 5 | 22 | Yes | Yes | **A-** | Good contract reference; add `required_modules` template wiring example |
| 12 | `DEMO_AND_COLLISION_LAB_HANDBOOK.md` | 205 | 9 | 5 | No | **No** | **B** | Add `## Related Documentation` + index in `EOS_ASSISTANT_KNOWLEDGE.md` |
| 13 | `EOS_BEST_PRACTICES_HANDBOOK.md` | 393 | 12 | 17 | Yes | **No** | **B+** | **Critical missing index in `EOS_ASSISTANT_KNOWLEDGE.md`**; link `rigorous-design-loop` & `eval-driven-feature` |
| 14 | `EXPERIMENTS_AND_AUTORESEARCH_HANDBOOK.md` | 180 | 2 | 30 | Yes | Yes | **B+** | Add 2–3 copyable `exp` CLI/output examples (only 2 code blocks) |
| 15 | `FORMAL_VERIFICATION_HANDBOOK.md` | 383 | 8 | 40 | No | **No** | **B+** | **Critical missing index in `EOS_ASSISTANT_KNOWLEDGE.md`**; add `## Related Documentation` |
| 16 | `HOT_PATH_PROFILING_AND_SPEEDUP_HANDBOOK.md` | 104 | 2 | 13 | Yes | Yes | **C+** | **Thin (`104` lines, `2` code blocks)** + **Stale counts** (`line 100`: `20 templates / 13 blueprints` -> `23 / 14`); add real `cProfile` + `perf-hotpath-audit` output example |
| 17 | `IDE_PLUGINS_AND_GITHUB_BRIDGE_HANDBOOK.md` | 339 | 12 | 55 | Yes | Yes | **A** | Comprehensive; verify `14` slash commands list matches `plugins/` |
| 18 | `INBOX_TRIAGE_AND_EMAIL_BRIDGE_HANDBOOK.md` | 183 | 6 | 17 | Yes | Yes | **A-** | Clean; link `COMMUNITY_SUPPORT_CONTROL_PLANE_HANDBOOK.md` |
| 19 | `INCIDENT_AND_RECOVERY_RUNBOOK.md` | 420 | 20 | 20 | No | **No** | **B+** | **Important missing index in `EOS_ASSISTANT_KNOWLEDGE.md`**; add `## Related Documentation` |
| 20 | `KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md` | 389 | 13 | 16 | Yes | **No** | **B+** | Index in `EOS_ASSISTANT_KNOWLEDGE.md`; cross-link `KNOWLEDGE_FACTORY_HANDBOOK.md` |
| 21 | `KNOWLEDGE_FACTORY_HANDBOOK.md` | 118 | 2 | 5 | Yes | Yes | **C+** | **Thin (`118` lines, `2` code blocks)**; add `eos knowledge flag` example, `KFL-*` YAML front-matter snippet, and `~/.eos/repos.yaml` cross-repo example |
| 22 | `LEAN_PROOF_SWARMS_HANDBOOK.md` | 307 | 11 | 29 | Yes | Yes | **A** | Deep, actionable |
| 23 | `LOCAL_METASWARM_HANDBOOK.md` | 711 | 31 | 68 | No | Yes | **A-** | Very thorough; add `## Related Documentation` + trim any pre-v1.6 duplication |
| 24 | `METASWARM_MASTER_ORCHESTRATOR_HANDBOOK.md` | 344 | 11 | 27 | No | Yes | **A-** | Add `## Related Documentation`; link `AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md` |
| 25 | `MULTI_USER_METASWARM_ADMIN_HANDBOOK.md` | 449 | 17 | 34 | No | **No** | **B+** | Add `## Related Documentation` + index in `EOS_ASSISTANT_KNOWLEDGE.md` |
| 26 | `OPENRESEARCH_AND_SCIENTIFIC_SWARMS_HANDBOOK.md` | 224 | 6 | 30 | Yes | Yes | **A** | Clean, well-structured |
| 27 | `POWER_WORKFLOWS_HANDBOOK.md` | 154 | 6 | 0 | Yes | Yes | **B** | Zero option/summary tables (`tbl=0`), scoped to `v1.5.0`; add Workflow 7 (`v1.9.0` Policy Studio + Knowledge Factory) or quick-reference matrix |
| 28 | `PROGRAM_ORCHESTRATOR_HANDBOOK.md` | 350 | 11 | 33 | No | Yes | **A-** | Add `## Related Documentation` |
| 29 | `PR_PROOF_PACKETS_AND_TRUST_HANDBOOK.md` | 343 | 12 | 43 | Yes | Yes | **A** | Very clear beginner walkthrough |
| 30 | `RECALL_TRIGGERS_AND_BAKEOFF_HANDBOOK.md` | 229 | 9 | 22 | Yes | Yes | **A** | Strong coverage of `recall`, `wake_on:`, `bakeoff`, `#epic` rooms, `sim-lab` |
| 31 | `RELEASES_AND_POSTMORTEMS_HANDBOOK.md` | 133 | 4 | 16 | Yes | Yes | **B-** | **Thin (`133` lines)**; Section 6 is 1 sentence; add sample `REL-*` + `INC-*` card YAML & `release_playbook:` config snippet |
| 32 | `RESEARCH_AND_THEORY_HANDBOOK.md` | 483 | 12 | 28 | Yes | **No** | **B+** | Index in `EOS_ASSISTANT_KNOWLEDGE.md`; fix 4 stubby 1-line subheadings near end |
| 33 | `RIGOROUS_DESIGN_METHODOLOGY_HANDBOOK.md` | 104 | 1 | 10 | Yes | Yes | **C** | **Thin (`104` lines, `1` code block)** + **Stale (`line 3`: `"13th native slash command"` -> `14th`)**; add concrete critic prompt template, design-brief output example, and when-to-skip vs run examples |
| 34 | `RULES_AND_CONFLICT_LINTER_HANDBOOK.md` | 239 | 6 | 21 | No | **No** | **B** | Add `## Related Documentation` + index in `EOS_ASSISTANT_KNOWLEDGE.md` |
| 35 | `SRE_AND_INCIDENT_OPS_HANDBOOK.md` | 100 | 2 | 5 | Yes | Yes | **C+** | **Thinnest handbook (`100` lines, `2` code blocks)**; Section 5 is 1 line; embed concrete `_eos/AUTOMATIONS.md` snippet, sample `INC-*` card YAML, and escalation decision matrix |
| 36 | `TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md` | 211 | 4 | 43 | Yes | Yes | **C** | **Stale tables (`lines 48, 95, 107`)**: lists `20` card templates (missing `3`) & `13` blueprints (missing `1`), wrong `system-redesign-audit` topology, omits the `9` mandate templates |
| 37 | `TERMINAL_CONTROL_ROOM_AND_FINOPS_HANDBOOK.md` | 186 | 5 | 21 | Yes | Yes | **A-** | Good; clarify `eos top` empty-repo behavior and keybinding cheat-sheet |
| 38 | `TRACKER_AND_CRM_BRIDGE_HANDBOOK.md` | 301 | 10 | 26 | Yes | Yes | **A** | Thorough provider setup & guardrails |
| 39 | `WEBHOOKS_AND_AUTOMATION_BRIDGES_HANDBOOK.md` | 308 | 5 | 47 | Yes | Yes | **A** | Very thorough |
| 40 | `WORKTREE_AND_REWIND_HANDBOOK.md` | 205 | 5 | 21 | Yes | Yes | **A** | Crisp, actionable |

---

## Self-Audit Scorecard: Blueprints (`14`), Card Templates (`23`) & Mandates (`9`)

### Blueprints (`framework/eos_templates/blueprints/*.yaml`) — `14 / 14`
All 14 blueprints parse cleanly, have valid `depends_on` DAGs, valid `template:` references, and zero undeclared `{{var}}` substitutions. Specific quality/consistency findings:
- **`system-redesign-audit.yaml:31-36`:** `remediation_plan` sets `depends_on: [cross_seam, visual_review]` where `visual_review` is conditional (`when: "has_ui=true"`). Verified `eos_blueprints.py` prunes skipped deps cleanly, **but** `TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md:107` erroneously describes a `refactor` card that does not exist in `system-redesign-audit.yaml`.
- **`hardened-epic.yaml:13-30`, `profile-guided-speedup.yaml:12-30`, `rigorous-design-loop.yaml:5-31`, `system-redesign-audit.yaml:5-29`, `verified-release.yaml:5-43`:** Blueprint-level `vars` used for `when:` conditions or forwarded to child templates (`mode`, `has_ui`, `include_native_eval`, `rollback_plan`) work at runtime, **but** the blueprint descriptions do not explicitly state which variables control conditional `when:` skipping vs text substitution (`mode` in `rigorous-design-loop` should document valid values `visual_ui | product_workflow | system_api_data | redesign_audit`).
- **`hygiene-and-docs-sweep.yaml`:** Has `5` inline cards with solid scope/acceptance; could link `scripts/check_eos_invariants.py` or `epic.py stale --strict` explicitly in checklist guidance for EOS-style repos.

### Card Templates (`framework/eos_templates/cards/*.yaml`) — `23 / 23`
- **Missing `required_modules` on module-dependent templates (`P1`):**
  - `autoresearch-run.yaml:4` uses `stage: EXP` and `extra_meta` (`wave`, `metric_name`, `metric_direction`) which **require `--with-module experiments`**, yet lacks `required_modules: [experiments]` (unlike `release-formal-qa.yaml:7` which properly sets `required_modules: [releases]`). Applying `epic.py new EXP-01 --template autoresearch-run` without `experiments` enabled fails confusingly with an invalid-stage error instead of telling the user to enable `experiments`!
  - `lean-sorry-fill.yaml` and `lean-audit.yaml` lack `required_modules: [lean]` (even though their scopes call `epic.py lean audit` / Lean 4 module workflows).
- **Thin card template scopes (`P2`):**
  - `human-gate.yaml:11-14` (`scope_len=125` chars): Very sparse 1-sentence scope; should prompt for concrete decision options, rollback impact, and `DEC-*` registration/resolution command.
  - `ui-showcase-deck.yaml:9-12` (`scope_len=147` chars): Lacks viewport checklist (`1440×900` Light/Dark, `390×844` Mobile, RTL) and `captions.json` format hint.
  - `cross-seam-hunt.yaml:9-15` (`scope_len=278`, `acc_len=98`) & `cold-eye-align.yaml:9-15` (`acc_len=101`): Useful but terse compared to `perf-hotpath-audit.yaml` (`690` chars) and `knowledge-card.yaml` (`585` chars); expanding with concrete seam categories (auth, cache, path containment, serialization, contract drift) makes cold agent execution noticeably sharper.

### Mandate Templates (`framework/eos_templates/mandates/*.yaml`) — `9 / 9`
All 9 mandate presets (`solo-builder`, `oss-maintainer-community`, `full-team-engineering`, `community-support`, `docs-knowledge-factory`, `executive-private-backoffice`, `research-formal-methods`, `security-appsec`, `sre-operations`) parse cleanly with consistent `dials` (`8` keys) and `rules` (`4–6` AST rules each). Minor UX gap: `list_mandate_templates()` puts the 3 `guided_primary` presets first, while the remaining 6 appear in the Dashboard `"Browse all 9 templates"` `<select>` without their `description` or `dials` summary visible before clicking Save (`app.js:16197-16202`).

---

## Prioritized Remediation Backlog (`P0` / `P1` / `P2`)

### For `S2-03` — Dashboard UX, Hybrid Chat, CLI Ergonomics & 14-Language i18n

#### `P0` (Broken / Misleading Core User Flows)
1. **Render Policy Studio Simulation Results (`app.js:16271-16276, 19147-19156`):** Display `state.policyStudioSim` results (per-scenario `allow`/`deny`/`shadow` verdict + rule hit) directly beneath `#govRunLintSimBtn` so clicking `"Run Policy Lint & Simulate"` gives immediate, clear output.
2. **Fix Policy Studio Chat Mode (`app.js:18729-18756`, `eos_site.py:2960-2984`):** Either parse natural-language wizard intents / parameter adjustments (`daily_cap`, `shadow`/`enforced`, `L1`/`L2`/`L3`, `preset`, `/help`) in `_run_policy_studio_action(mode="wizard")` OR clearly label and route it through structured policy commands + LLM provider (when configured) so user prompts are never silently discarded.
3. **Preserve Policy Studio Form State Across Clicks & Fix `#govSaveGuidelinesBtn` (`app.js:16186-16277, 19089-19146`):** Sync `#govDailyCapInput`, `#govAllTemplatesSel`, and the 4 dials on `input`/`change` before any `renderAudit()`, preserve `<details id="govAdvancedDetails">` open state, and replace misleading `#govSaveGuidelinesBtn` ("Save Guidelines" under immutable Constitution) with a properly placed **"Save Thresholds & Dials"** button inside the Dials block.
4. **Live-Update `#settingsKeyBadge` on Provider Change (`app.js:18084-18092, 18284-18296`):** Update `#settingsKeyBadge` dynamically inside `syncProviderMeta()` and on `#settingsKeyEnvInput` input (plus warn immediately if a user pastes a raw secret prefix like `sk-`/`AIza`/`ghp_`), backed by a lightweight env-var presence check or clean client state so switching providers never shows stale `"No API key required"`.

#### `P1` (High-Impact UX, RTL/Mobile, CLI & i18n Gaps)
5. **Fix Mobile `<720px` & RTL `ar`/`he` Layout Bugs (`styles.css`, `app.js`):**
   - Add `@media (max-width: 720px)` rules for `.chat-drawer` (docked full-viewport sheet `inset: 0; width: 100vw; border-radius: 0`), wrap/compact `.chat-header` buttons so the title doesn't crush on `390px`, and clamp `.kanban-col { max-width: 92vw !important; }` on `<640px` so desktop-saved inline widths don't cause horizontal overflow.
   - Add `[dir="rtl"]` / logical `text-align: start` (or explicit `dir="ltr"` isolation on code tokens) for the 8 unflipped CSS rules (`styles.css:2600, 5220, 5949, 6163, 6328, 6337, 6350, 6722`).
6. **Eliminate Hardcoded English & Backfill Untranslated Locale Keys (`app.js`, `eos_chat_store.py`, `i18n/*.json`):**
   - Replace all `10` hardcoded HTML attributes in `app.js` (`2803, 2808, 2811, 4193, 4219, 7694, 10130, 10510, 16086, 18082`), hardcoded `"Article "` + fallback articles (`16147-16153, 16262`), `"external"` (`16066`), and `boardComposeKind` select labels (`11883`) with `t(...)` i18n keys across all 14 locales; localize `PROVIDER_CATALOG` labels/notes in the frontend via `settings.provider.<id>.*` keys.
   - Translate the `30–82` remaining identical-to-English UI strings in `de.json`, `pt.json`, `es.json`, `nl.json`, `fr.json`, and `it.json` (keeping genuine proper nouns like `Antigravity`, `Cursor`, `Devin`, `Kanban` untouched).
7. **Zero-Tax & Read-Only Onboarding Polish (`app.js:13018-13515, 16369-16379`):**
   - Add a dismissible **"Read-Only View"** banner when served via `epic.py site serve` without `--writable` explaining how to enable Dashboard mutations (`epic.py site serve --writable`).
   - Add a compact **"Getting Started"** card on Overview when a repo only has its starter epic (`EPIC_000_EOS` / `EPIC_001_XRY`) and `0` done cards.
   - When `!isGovernanceOptedIn()`, render a clean single-panel Zero-Tax opt-in preview on the `Autopilot & Policy (Off)` subtab rather than dumping all 4 studio panels prematurely.
8. **Plain-English UI Copy & Jargon Reduction (`en.json` + all 13 locales, `app.js`):**
   - Clarify `"EOS Chat"` subtitle/empty state (`"Built-In Commands Only ($0, No AI)"` vs configuring Ollama/API in Settings) and add a direct `"Configure AI Model"` button inside the welcome chat bubble when `provider === "local"`.
   - Soften opaque jargon labels in `en.json` (`Negative Memory` -> `Failed Attempts`, `Split-Brain _eos/` -> `Diverged _eos/ Copies`, `Ignore recency decay (--no-decay)` -> `Include older items (ignore recency decay)`, `Skeptic Checks` -> `Cross-Model QA Checks`) while preserving technical terms in tooltips.
   - In `[Disagree & Roll Back]` modal (`app.js:16050-16097`), display the target decision's title & summary above the blast radius list.
   - In Recall drawer (`app.js:21484-21520`), collapse or hide `0`-hit group cards by default when a query is active so results & bridges stay scannable.
9. **CLI Ergonomics & Help Overhaul (`epic.py`, `eos_init.py`, `eos_email_cos.py`):**
   - Add an `eos govern` / `epic.py govern` command or alias routing cleanly to Policy Studio / Mandate & Decision overview (matching `/eos-govern`), and fix `epic.py site --help` (`epic.py:13655`) to say `"interactive (or read-only)"` instead of `"read-only"`.
   - Group `epic.py --help` (`epic.py:13131-14675`) into readable workflow categories in `epilog` (Core Workflow, Inspection & UI, Multi-Agent & Worktrees, Governance & Safety, Modules & Bridges) and separate `init` vs `init-epic` cleanly in help text.
   - Update `eos_init.py:1635-1673` (`format_init_summary`) to print a concrete **"Next 3 Steps"** block (including `python3 eos/epic.py site serve --writable`) for normal onboarding, not only `--trial`.
   - Wrap unhandled non-EOS validation/OS errors cleanly in `epic.py:19329-19376` (`--debug` for tracebacks).

#### `P2` (Polish & Ergonomics)
10. **Flight Recorder & Inspector Polish (`app.js:3406-3455, 16330-16351`):**
    - Add timestamps, human-friendly event-type badges, event filter chips, and `"Show all"` pagination to Flight Recorder (`app.js:16335`).
    - Group secondary card-inspector buttons (`Move Private`, `Archive`, `Trash`, `Copy Path`) into a compact secondary row or `"More actions ▾"` menu on mobile (`app.js:3406-3455`).
    - Add a selected-template `description` + `dials` preview card when browsing all 9 mandate templates (`app.js:16197-16202`), and unify/clarify `"Team & Trust"` (`openGovernanceModal`) vs `"Policy Studio"` (`renderGovernanceStudioHtml`).
    - Add per-file collapse toggles in Dirty Worktree Diff (`app.js:3072-3119`) and a visible active-room banner above `#boardTabPostForm` (`app.js:11870`).
    - Avoid duplicate Portfolio controls on narrow screens (`index.html:115-118`) and check `eos top` empty-repo message (`eos_top.py`).

---

### For `S2-04` — Handbooks, Assistant Knowledge & YAML Templates/Blueprints

#### `P0` / `P1` (Accuracy, Assistant Knowledge Retrieval & Module Safety)
1. **Fix Stale Counts & Topology Drift in Handbooks (`P1`):**
   - `docs/handbooks/TEMPLATES_BLUEPRINTS_AND_DECKS_HANDBOOK.md:48,95,107`: Update `20` -> `23` card templates (add `decision-gate`, `knowledge-card`, `knowledge-flag`), `13` -> `14` blueprints (add `knowledge-curator-loop`), add a section/table for the `9` mandate templates, and fix `system-redesign-audit` topology (`audit_brief -> cold_critics -> cross_seam -> visual_review -> remediation_plan -> signoff`, no `refactor`).
   - `docs/handbooks/HOT_PATH_PROFILING_AND_SPEEDUP_HANDBOOK.md:100`: Update `20 templates and 13 loop blueprints` -> `23` and `14`.
   - `docs/handbooks/RIGOROUS_DESIGN_METHODOLOGY_HANDBOOK.md:3`: Update `13th native slash command` -> `14th native slash command`.
   - `docs/handbooks/AUTONOMOUS_PROJECT_LIFECYCLE_HANDBOOK.md:25`: Clarify CLI `epic.py mandate` + `epic.py decide` (and `eos govern` once added in `S2-03`).
2. **Index All 11 Missing Handbooks in `framework/EOS_ASSISTANT_KNOWLEDGE.md` (`P1`):**
   - Add concise entries and links in `framework/EOS_ASSISTANT_KNOWLEDGE.md` for `ADOPTING_EXISTING_REPO_HANDBOOK.md`, `CHIEF_OF_STAFF_MCP_HANDBOOK.md`, `CLOUD_WORKERS_AND_SANDBOX_HANDBOOK.md`, `DEMO_AND_COLLISION_LAB_HANDBOOK.md`, `EOS_BEST_PRACTICES_HANDBOOK.md`, `FORMAL_VERIFICATION_HANDBOOK.md`, `INCIDENT_AND_RECOVERY_RUNBOOK.md`, `KNOWLEDGE_BASE_AND_NON_CODE_HANDBOOK.md`, `MULTI_USER_METASWARM_ADMIN_HANDBOOK.md`, `RESEARCH_AND_THEORY_HANDBOOK.md`, and `RULES_AND_CONFLICT_LINTER_HANDBOOK.md` so the `$0` Dashboard Chat Assistant covers 40/40 handbooks.
3. **Add `required_modules` to Module-Bound Card Templates (`P1`):**
   - Add `required_modules: [experiments]` to `framework/eos_templates/cards/autoresearch-run.yaml`.
   - Add `required_modules: [lean]` to `framework/eos_templates/cards/lean-sorry-fill.yaml` and `lean-audit.yaml`.
4. **Flesh Out the 5 Thinnest Handbooks (`P1`):**
   - `SRE_AND_INCIDENT_OPS_HANDBOOK.md` (100 lines -> add concrete `_eos/AUTOMATIONS.md` schedule block, sample `INC-*` YAML, escalation table).
   - `RIGOROUS_DESIGN_METHODOLOGY_HANDBOOK.md` (104 lines -> add `<30 LOC` vs `>=30 LOC` examples, Critic 1 & Critic 2 prompt checklist, sample `design-brief` output).
   - `HOT_PATH_PROFILING_AND_SPEEDUP_HANDBOOK.md` (104 lines -> add sample `cProfile` before/after benchmark receipt and `perf-hotpath-audit` workflow walkthrough).
   - `KNOWLEDGE_FACTORY_HANDBOOK.md` (118 lines -> add `KFL-*` front-matter example, `eos knowledge flag` example, `~/.eos/repos.yaml` multi-repo snippet).
   - `RELEASES_AND_POSTMORTEMS_HANDBOOK.md` (133 lines -> expand Section 6, add `REL-*`/`INC-*` YAML + `release_playbook:` example).

#### `P2` (Cross-Linking & Template Polish)
5. **Standardize `## Related Documentation` Across All 40 Handbooks (`P2`):** Add a consistent `## Related Documentation` section to the `13` handbooks currently missing it (`ADOPTING_EXISTING_REPO`, `AUTOPILOT_REFLEX_AND_ACP`, `CHIEF_OF_STAFF_MCP`, `CLOUD_WORKERS_AND_SANDBOX`, `COMMUNITY_SWARM_PORTAL`, `DEMO_AND_COLLISION_LAB`, `FORMAL_VERIFICATION`, `INCIDENT_AND_RECOVERY_RUNBOOK`, `LOCAL_METASWARM`, `METASWARM_MASTER_ORCHESTRATOR`, `MULTI_USER_METASWARM_ADMIN`, `PROGRAM_ORCHESTRATOR`, `RULES_AND_CONFLICT_LINTER`).
6. **Deepen Thin Card Templates & Blueprint Docs (`P2`):**
   - Expand `human-gate.yaml`, `ui-showcase-deck.yaml`, `cross-seam-hunt.yaml`, and `cold-eye-align.yaml` scopes/acceptance checklists.
   - Document valid `mode` enum values in `rigorous-design-loop.yaml` (`visual_ui | product_workflow | system_api_data | redesign_audit`) and `when:` conditional behavior in `system-redesign-audit.yaml` / `hardened-epic.yaml`.
   - Refresh `POWER_WORKFLOWS_HANDBOOK.md` with a summary workflow table (`tbl=0` currently) and `v1.6–v1.9` power workflows.

---

## Verification Scope & Untested Limits

- **Directly inspected & verified via file reads and read-only Python analysis:** `framework/site_assets/index.html`, `framework/site_assets/app.js`, `framework/site_assets/styles.css`, all 14 files in `framework/site_assets/i18n/`, `framework/eos_site.py`, `framework/eos_control.py`, `framework/eos_chat_store.py`, `framework/eos_init.py`, `framework/eos_blueprints.py`, `framework/eos_top.py`, `framework/eos_bakeoff.py`, `framework/eos_email_cos.py`, `framework/knowledge.py`, `framework/epic.py`, `framework/EOS_ASSISTANT_KNOWLEDGE.md`, all 41 markdown files in `docs/handbooks/`, all 14 blueprints + 23 cards + 9 mandates + 1 constitution under `framework/eos_templates/`, and live CLI `--help` runs via `/usr/bin/python3 framework/epic.py`.
- **Untested in Pass 1 (deferred to `S2-03` / `S3` Visual QA):** Live browser screenshot rendering (`1440×900` Light/Dark, `ar`/`he` RTL, `390×844` mobile) was not booted in this read-only Pass-1 discovery audit; CSS and DOM findings above are verified directly from source and must be visually confirmed in `S2-03` / `S3` via headless Chrome.
