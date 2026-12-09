(function () {
  "use strict";

  const _HAS_WINDOW = typeof window !== "undefined";
  const _HAS_DOCUMENT = typeof document !== "undefined";

  let SNAP = (_HAS_WINDOW && window.__EOS_SNAPSHOT__) || {
    meta: { repo_name: "EOS Dashboard", counts: {} },
    streams: [],
    epics: [],
    items: [],
    decisions: [],
    owner_inbox: [],
    dag: { nodes: [], edges: [] },
    knowledge: { nodes: [], edges: [] },
    audit: { stale_evidence: [], awaiting_owner: [], overdue_ledger: [], parse_errors: [] },
  };
  const LIVE_API = (_HAS_WINDOW && window.__EOS_LIVE_API__) || null;
  const RUNTIME = (_HAS_WINDOW && window.__EOS_RUNTIME__) || {
    live_api: LIVE_API,
    writable: false,
    csrf_token: null,
    action_api: null,
    chat_api: null,
  };

  // --- Zero-Dependency Frontend i18n Runtime ---
  const _DEFAULT_I18N_META = [
    { code: "en", nativeName: "English", englishName: "English", direction: "ltr", bcp47: "en-US" },
    { code: "es", nativeName: "Español", englishName: "Spanish", direction: "ltr", bcp47: "es" },
    { code: "fr", nativeName: "Français", englishName: "French", direction: "ltr", bcp47: "fr" },
    { code: "de", nativeName: "Deutsch", englishName: "German", direction: "ltr", bcp47: "de" },
    { code: "pt", nativeName: "Português", englishName: "Portuguese", direction: "ltr", bcp47: "pt" },
    { code: "ja", nativeName: "日本語", englishName: "Japanese", direction: "ltr", bcp47: "ja" },
    { code: "zh", nativeName: "简体中文", englishName: "Chinese (Simplified)", direction: "ltr", bcp47: "zh-Hans" },
    { code: "zh-TW", nativeName: "繁體中文", englishName: "Chinese (Traditional)", direction: "ltr", bcp47: "zh-Hant" },
    { code: "ar", nativeName: "العربية", englishName: "Arabic", direction: "rtl", bcp47: "ar" },
    { code: "ko", nativeName: "한국어", englishName: "Korean", direction: "ltr", bcp47: "ko" },
    { code: "hi", nativeName: "हिन्दी", englishName: "Hindi", direction: "ltr", bcp47: "hi" },
    { code: "it", nativeName: "Italiano", englishName: "Italian", direction: "ltr", bcp47: "it" },
    { code: "nl", nativeName: "Nederlands", englishName: "Dutch", direction: "ltr", bcp47: "nl" },
    { code: "he", nativeName: "עברית", englishName: "Hebrew", direction: "rtl", bcp47: "he" },
  ];

  const _EN_VM_FALLBACK = {
    "audit.rule_health": "Rule Health",
    "board.applications": "Community Applications Queue",
    "board.intent_action": "Decision / Reply Needed",
    "board.intent_fyi": "FYI · No Action Needed",
    "board.sentinels": "Overnight Chaining Sentinels",
    "export.md_heading": "EOS Dashboard Export — {tab}",
    "kanban.delete_empty_confirm": "Delete empty custom stream {stream}?",
    "kanban.default_stream_hide_hint": "Default stream — use Hide instead",
    "kanban.drag_disabled_virtual": "Priority drag disabled in virtual Recently Added lane — drag inside an epic/stream column",
    "kanban.recently_added": "Recently Added",
    "kanban.virtual_col_hide_hint": "Virtual column — use Hide instead",
    "modules.active_btn_prefix": "Module: {label} ▾",
    "modules.experiments": "Experiments",
    "modules.lean": "Lean 4 Proofs",
    "modules.ops": "Ops & Runbooks",
    "modules.releases": "Releases",
    "modules.theory": "Theory & Reasoning",
    "modules.theory.relation_warnings": "Relation warnings ({count})",
    "overview.awaiting_prefix": "Awaiting {who}",
    "palette.action_audit": "Audit & Rules (Rule Health)",
    "palette.action_dag_map": "Graphs: Dependency DAG — All Epics Bird's-Eye Map",
    "palette.action_kg": "Graphs: Knowledge Graph",
    "palette.action_portfolio": "Open Multi-Repo Portfolio Drawer",
    "palette.module_prefix": "Module",
    "progress_map.unscheduled_lane": "Unscheduled (no timestamps) — {count} {unit}",
    "tabs.modules": "Modules ▾",
    "trust.skew_hint_title": "Common benign cause:",
  };

  let _currentLocale = "en";
  let _i18nSetSeq = 0;
  const _i18nCatalogs = new Map();

  function getLocalesMeta() {
    const raw = _HAS_WINDOW && Array.isArray(window.__EOS_I18N_META__) && window.__EOS_I18N_META__.length
      ? window.__EOS_I18N_META__
      : _DEFAULT_I18N_META;
    return raw.filter((item) => item && typeof item.code === "string" && item.code);
  }

  function _tryNormalizeLocale(raw) {
    if (raw == null) return null;
    const s = String(raw).trim().replace(/_/g, "-").toLowerCase();
    if (!s) return null;
    const parts = s.split("-").filter(Boolean);
    if (!parts.length) return null;
    const metaList = getLocalesMeta();
    const byLower = new Map(metaList.map((m) => [m.code.toLowerCase(), m.code]));
    if (parts[0] === "zh") {
      for (let i = 1; i < parts.length; i += 1) {
        if (parts[i] === "tw" || parts[i] === "hk" || parts[i] === "mo" || parts[i] === "hant") {
          return byLower.get("zh-tw") || "zh-TW";
        }
      }
      return byLower.get("zh") || "zh";
    }
    let base = parts[0];
    if (base === "iw") base = "he";
    if (base === "in") base = "hi";
    return byLower.get(base) || null;
  }

  function normalizeLocale(raw) {
    return _tryNormalizeLocale(raw) || "en";
  }

  function detectBrowserLocale() {
    try {
      if (typeof navigator !== "undefined" && navigator) {
        const langs = Array.isArray(navigator.languages) && navigator.languages.length
          ? navigator.languages
          : navigator.language
          ? [navigator.language]
          : [];
        for (let i = 0; i < langs.length; i += 1) {
          const hit = _tryNormalizeLocale(langs[i]);
          if (hit) return hit;
        }
      }
    } catch (_err) {}
    return "en";
  }

  function getLocaleMeta(code) {
    const target = normalizeLocale(code == null ? _currentLocale : code);
    const list = getLocalesMeta();
    return list.find((m) => m.code === target) || list.find((m) => m.code === "en") || _DEFAULT_I18N_META[0];
  }

  function getCurrentLocale() {
    return _currentLocale;
  }

  function t(key, vars) {
    const k = String(key == null ? "" : key);
    if (!k) return "";
    let template = null;
    if (_currentLocale !== "en") {
      const activeCat = _i18nCatalogs.get(_currentLocale);
      if (activeCat && Object.prototype.hasOwnProperty.call(activeCat, k) && typeof activeCat[k] === "string" && activeCat[k] !== "") {
        template = activeCat[k];
      }
    }
    if (template === null) {
      const enWin = _HAS_WINDOW && window.__EOS_I18N_EN__ && typeof window.__EOS_I18N_EN__ === "object"
        ? window.__EOS_I18N_EN__
        : null;
      if (enWin && Object.prototype.hasOwnProperty.call(enWin, k) && typeof enWin[k] === "string" && enWin[k] !== "") {
        template = enWin[k];
      } else {
        const enCached = _i18nCatalogs.get("en");
        if (enCached && Object.prototype.hasOwnProperty.call(enCached, k) && typeof enCached[k] === "string" && enCached[k] !== "") {
          template = enCached[k];
        } else if (Object.prototype.hasOwnProperty.call(_EN_VM_FALLBACK, k)) {
          template = _EN_VM_FALLBACK[k];
        }
      }
    }
    if (template === null) template = k;
    if (!vars || typeof vars !== "object") return template;
    return String(template).replace(/\{([a-zA-Z0-9_]+)\}/g, (match, name) => {
      if (Object.prototype.hasOwnProperty.call(vars, name) && vars[name] !== undefined && vars[name] !== null) {
        return String(vars[name]);
      }
      return match;
    });
  }

  function formatLocalizedNumber(n, opts) {
    const num = Number(n);
    if (!Number.isFinite(num)) return String(n == null ? "" : n);
    const meta = getLocaleMeta(_currentLocale);
    try {
      if (typeof Intl !== "undefined" && typeof Intl.NumberFormat === "function") {
        return new Intl.NumberFormat((meta && meta.bcp47) || "en-US", opts || undefined).format(num);
      }
    } catch (_err) {}
    return String(num);
  }

  function formatLocalizedDate(dateOrIso, opts) {
    if (dateOrIso == null || dateOrIso === "") return "";
    let d;
    if (dateOrIso instanceof Date) {
      d = dateOrIso;
    } else if (typeof dateOrIso === "number") {
      d = new Date(dateOrIso);
    } else {
      const ms = typeof parseRecencyEpochMs === "function" ? parseRecencyEpochMs(dateOrIso) : 0;
      d = ms ? new Date(ms) : new Date(String(dateOrIso));
    }
    if (!(d instanceof Date) || Number.isNaN(d.getTime())) {
      return String(dateOrIso);
    }
    const meta = getLocaleMeta(_currentLocale);
    try {
      if (typeof Intl !== "undefined" && typeof Intl.DateTimeFormat === "function") {
        return new Intl.DateTimeFormat((meta && meta.bcp47) || "en-US", opts || undefined).format(d);
      }
    } catch (_err) {}
    return String(dateOrIso);
  }

  function applyStaticI18n(root) {
    if (!_HAS_DOCUMENT) return;
    const scope = root || document;
    if (!scope || typeof scope.querySelectorAll !== "function") return;
    scope.querySelectorAll("[data-i18n]").forEach((el) => {
      const k = el.getAttribute("data-i18n");
      if (k) el.textContent = t(k);
    });
    scope.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
      const k = el.getAttribute("data-i18n-placeholder");
      if (k) {
        const val = t(k);
        el.placeholder = val;
        if (typeof el.setAttribute === "function") el.setAttribute("placeholder", val);
      }
    });
    scope.querySelectorAll("[data-i18n-title]").forEach((el) => {
      const k = el.getAttribute("data-i18n-title");
      if (k) el.title = t(k);
    });
    scope.querySelectorAll("[data-i18n-aria-label]").forEach((el) => {
      const k = el.getAttribute("data-i18n-aria-label");
      if (k && typeof el.setAttribute === "function") el.setAttribute("aria-label", t(k));
    });
  }

  async function loadLocaleCatalog(code) {
    const norm = normalizeLocale(code);
    const enCatalog = (_HAS_WINDOW && window.__EOS_I18N_EN__ && typeof window.__EOS_I18N_EN__ === "object")
      ? window.__EOS_I18N_EN__
      : (_i18nCatalogs.get("en") || {});
    if (norm === "en") {
      return enCatalog;
    }
    if (_i18nCatalogs.has(norm)) {
      return _i18nCatalogs.get(norm);
    }
    const bundles = _HAS_WINDOW && window.__EOS_I18N_BUNDLES__ && typeof window.__EOS_I18N_BUNDLES__ === "object"
      ? window.__EOS_I18N_BUNDLES__
      : null;
    if (bundles && bundles[norm] && typeof bundles[norm] === "object") {
      _i18nCatalogs.set(norm, bundles[norm]);
      return bundles[norm];
    }
    if (typeof fetch === "function") {
      const baseApi = (RUNTIME && typeof RUNTIME.i18n_api === "string" && RUNTIME.i18n_api)
        ? RUNTIME.i18n_api.replace(/\/+$/, "")
        : "/api/i18n";
      const url = `${baseApi}/${encodeURIComponent(norm)}.json`;
      try {
        const res = await fetch(url, { cache: "no-store" });
        if (res && res.ok) {
          const data = await res.json();
          if (data && typeof data === "object" && !Array.isArray(data)) {
            _i18nCatalogs.set(norm, data);
            return data;
          }
        }
      } catch (_err) {}
    }
    return enCatalog;
  }

  function _applyDocumentLocaleAttrs(meta) {
    if (!_HAS_DOCUMENT || !document.documentElement || !meta) return;
    document.documentElement.lang = meta.bcp47 || meta.code || "en-US";
    document.documentElement.dir = meta.direction === "rtl" ? "rtl" : "ltr";
    if (typeof document.documentElement.setAttribute === "function") {
      document.documentElement.setAttribute("lang", document.documentElement.lang);
      document.documentElement.setAttribute("dir", document.documentElement.dir);
    }
  }

  async function setLocale(code, opts) {
    const options = opts && typeof opts === "object" ? opts : {};
    const norm = normalizeLocale(code);
    const seq = ++_i18nSetSeq;
    await loadLocaleCatalog(norm);
    if (seq !== _i18nSetSeq) return _currentLocale;
    _currentLocale = norm;
    const meta = getLocaleMeta(norm);
    if (options.persist !== false) {
      try {
        localStorage.setItem("eos-ui-locale", norm);
      } catch (_err) {}
    }
    if (options.persist !== false && options.broadcast !== false && typeof broadcastSyncEvent === "function") {
      broadcastSyncEvent("locale-change", { locale: norm });
    }
    _applyDocumentLocaleAttrs(meta);
    if (_HAS_DOCUMENT) {
      const repoName = (SNAP && SNAP.meta && SNAP.meta.repo_name) || t("topbar.brand_title");
      document.title = `${repoName} — ${t("topbar.brand_title")}`;
      if (!options.skipRender) {
        applyStaticI18n();
        if (typeof updateHeader === "function") updateHeader();
        if (typeof renderActiveTab === "function") renderActiveTab();
        if (typeof syncPopoutIndicators === "function") syncPopoutIndicators();
        if (state && state.chatOpen && typeof renderChat === "function") renderChat();
        const inspDlg = document.getElementById("inspectorDialog");
        if (inspDlg && inspDlg.open) {
          if (state.activeInspectorUid === "__settings__" && typeof openSettingsModal === "function") {
            await openSettingsModal({ preserveOpen: true });
          } else if (state.activeInspectorUid && typeof openItemInspector === "function") {
            openItemInspector(state.activeInspectorUid);
          }
        }
      }
    }
    return norm;
  }

  const __EOS_I18N_API__ = {
    normalizeLocale,
    detectBrowserLocale,
    getLocalesMeta,
    getLocaleMeta,
    getCurrentLocale,
    t,
    formatLocalizedNumber,
    formatLocalizedDate,
    applyStaticI18n,
    loadLocaleCatalog,
    setLocale,
  };
  if (_HAS_WINDOW) {
    window.__EOS_I18N_API__ = __EOS_I18N_API__;
  }

  const state = {
    tab: "overview",
    globalQuery: "",
    kanbanMode: "stream", // "stream" | "status"
    kanbanQuery: "",
    kanbanStream: "all",
    kanbanEpic: "all",
    kanbanTag: "all",
    kanbanQuickFilter: "all", // "all" | "open" | "claimed" | "ready" | "bugs" | "blocked"
    kanbanHideDone: false,
    kanbanCompact: false,
    kanbanColsMenuOpen: false,
    selectedEpicId: null,
    epicsAutoFollow: true,
    selectedSpecKey: "master",
    epicSort: "newest", // "newest" | "oldest" | "num_desc" | "num_asc" | "active"
    epicQuery: "",
    epicStatusFilter: "all", // "all" | "open" | "attention" | "complete" | "deferred"
    epicLimit: 25,
    dagEpic: null,
    dagAutoFollow: true,
    dagLayout: "cluster", // "cluster" | "flat" (for All Epics view)
    dagHighlightCritical: true,
    dagShowRelated: true,
    dagZoom: null,
    dagPanX: 16,
    dagPanY: 16,
    kgQuery: "",
    kgKind: "all",
    kgStream: "all",
    kgStaleOnly: false,
    kgSort: "newest", // "newest" | "oldest" | "alpha"
    kgLimit: 120,
    kgSelectedNodeId: null,
    auditQuery: "",
    auditDecisionsQuery: "",
    auditDecisionsLimit: 25,
    auditQueueLimit: 25,
    auditInboxLimit: 25,
    auditSort: "newest", // "newest" | "oldest" | "epic" | "standing"
    auditQueueView: null, // null (auto) | "all_followups" | "overdue" | "upcoming" | "awaiting" | "stale"
    chatOpen: false,
    chatLoaded: false,
    chatMessages: [],
    chatActivePhase: "phase-001",
    chatSelectedPhase: "phase-001",
    chatViewingArchive: false,
    chatSelectedSummary: "",
    chatPhases: [],
    chatTokenMeter: null,
    chatHistoryOpen: false,
    chatSearchQuery: "",
    chatSearchHits: [],
    chatSettings: null,
    chatFabHidden: (() => {
      try {
        return localStorage.getItem("eos_chat_fab_hidden") === "1";
      } catch (e) {
        return false;
      }
    })(),
    pendingProposals: new Map(),
    activeInspectorUid: null,
    activeInspectorForm: null, // "follow_on" | "inbox" | "hold" | "answer" | "ledger" | null
    boardKindFilter: "all", // "all" | "handoff" | "qa" | "proposal" | "debug" | "warning" | "request" | "note" | "reservation"
    boardReplyTo: "",
    boardComposeTo: "@all",
    boardComposeKind: "note",
    boardDraftMessage: "",
    boardThreadId: "",
    boardAgentOnly: false,
    humanAttentionCollapsed: null,
    editingModItemId: null,
    editingModText: "",
    boardArchiveSelected: "", // "" = active board | "board-NNN" = viewing archive
    boardArchiveData: null,
    boardSearchQuery: "",
    boardSearchHits: null,
    graphsMode: "dag", // "dag" | "knowledge"
    activeModule: null,
    isPopout: false,
    popoutTabId: null,
    _dockBackSent: false,
    rulesCheckReport: null,
    rulesCheckLoading: false,
    rulesCheckError: "",
    rulesCheckRepo: null,
    worktreesData: null,
    worktreesLoading: false,
    worktreesError: "",
    worktreesRepo: null,
    worktreesGcResult: null,
    worktreesGcConfirmOpen: false,
    finopsData: null,
    finopsLoading: false,
    finopsError: "",
    finopsRepo: null,
    finopsEpicFilter: "all",
    finopsShareCardMarkdown: "",
    recallOpen: false,
    recallQuery: "",
    recallEpic: "all",
    recallNoDecay: false,
    recallData: null,
    recallLoading: false,
    recallError: "",
    recallRepo: null,
    wakeTriggersData: null,
    wakeTriggersLoading: false,
    wakeTriggersError: "",
    wakeTriggersRepo: null,
    bakeoffsData: null,
    bakeoffsLoading: false,
    bakeoffsError: "",
    bakeoffsRepo: null,
    bakeoffSelectedId: "",
    autopilotData: null,
    autopilotLoading: false,
    autopilotError: "",
    autopilotRepo: null,
    autopilotKillReason: "",
    autopilotKillConfirm: false,
    autopilotKillSubmitting: false,
    roomChannel: "all",
    boardReplyEpic: "",
    templatesCatalog: null,
    templatesLoading: false,
    boardApplicationsData: null,
    boardApplicationsLoading: false,
    boardApplicationsError: "",
    desktopAlertsEnabled: (() => {
      try {
        return localStorage.getItem("eos-desktop-alerts") === "1";
      } catch (e) {
        return false;
      }
    })(),
    isDragging: false,
    kanbanColLimits: {},
    chronologyGroup: "all", // "all" | "cards" | "decisions" | "owner_inbox" | "board" | "pause" | "checkpoints"
    chronologyEpic: "all",
    chronologyActor: "all",
    chronologyWindow: "all", // "all" | "24h" | "7d" | "30d"
    chronologyQuery: "",
    chronologyLimit: 40,
    chronologyEvents: null,
    chronologyHash: "",
    chronologyLoading: false,
    collapsedPanes: (() => {
      try {
        const raw = localStorage.getItem("eos_collapsed_panes");
        const parsed = raw ? JSON.parse(raw) : {};
        return parsed && typeof parsed === "object" ? parsed : {};
      } catch (e) {
        return {};
      }
    })(),
    epicQueueRevs: {},
    progressMapMode: "subway", // "subway" | "grid" | "gantt"
    progressMapColor: "status", // "status" | "actor"
    progressMapEpic: null, // null = auto (>80 cards -> active epic, else "all")
    progressMapAutoFollow: true,
    expandedOverviewEpics: {},
    upstreamUpdateOptIn: (() => {
      try {
        return localStorage.getItem("eos-check-updates-opt-in") === "1";
      } catch (e) {
        return false;
      }
    })(),
    upstreamUpdateResult: null,
    upstreamUpdateLoading: false,
    dismissedDiskUpgradeSig: "",
    dismissedReloadVersion: "",
    dismissedUpstreamTag: "",
    serverVersionStatus: null,
    moduleTableSorts: {}, // key -> { col, dir: "asc" | "desc" }
    autoRefresh: (() => {
      try {
        return localStorage.getItem("eos-auto-refresh") !== "0";
      } catch (e) {
        return true;
      }
    })(),
  };

  // --- Perf-3 Indexes, Race Hygiene, Identity & Network Helpers ---
  const NATURAL_COLLATOR = new Intl.Collator(undefined, { numeric: true, sensitivity: "base" });
  let fetchSeq = 0;
  let snapshotEtag = "";
  let boardEtag = "";
  let knownBootId = RUNTIME.server_boot_id || null;
  let serverRestartFlagged = false;
  const INITIAL_EOS_VERSION = String(
    RUNTIME.eos_version || (SNAP && SNAP.meta && SNAP.meta.eos_version) || ""
  ).trim();
  const docCache = new Map();

  let SNAP_IDX = {
    itemsByUid: new Map(),
    itemsByEpicAndId: new Map(),
    itemsById: new Map(),
    epicsById: new Map(),
    decisionsByUid: new Map(),
    cardsByEpic: new Map(),
    boardMsgsByCard: new Map(),
  };

  function rebuildSnapIndex(snap) {
    const s = snap || SNAP || {};
    const itemsByUid = new Map();
    const itemsByEpicAndId = new Map();
    const itemsById = new Map();
    const epicsById = new Map();
    const decisionsByUid = new Map();
    const cardsByEpic = new Map();
    const boardMsgsByCard = new Map();

    (s.epics || []).forEach((ep) => {
      if (ep && ep.id) epicsById.set(ep.id, ep);
    });
    (s.items || []).forEach((it) => {
      if (!it) return;
      if (it.uid) itemsByUid.set(it.uid, it);
      if (it.item_kind === "card") {
        if (it.epic_id && it.id) itemsByEpicAndId.set(`${it.epic_id}/${it.id}`, it);
        if (it.id && !itemsById.has(it.id)) itemsById.set(it.id, it);
        if (it.epic_id) {
          if (!cardsByEpic.has(it.epic_id)) cardsByEpic.set(it.epic_id, []);
          cardsByEpic.get(it.epic_id).push(it);
        }
      }
    });
    (s.decisions || []).forEach((d) => {
      if (!d) return;
      if (d.uid) decisionsByUid.set(d.uid, d);
      if (d.id && !decisionsByUid.has(d.id)) decisionsByUid.set(d.id, d);
    });
    const bMsgs = (s.board && Array.isArray(s.board.messages)) ? s.board.messages : [];
    bMsgs.forEach((m) => {
      if (!m || !m.card) return;
      const cid = String(m.card).trim();
      const epid = String(m.epic || "").trim();
      if (epid) {
        const key = `${epid}/${cid}`;
        if (!boardMsgsByCard.has(key)) boardMsgsByCard.set(key, []);
        boardMsgsByCard.get(key).push(m);
      }
      if (!boardMsgsByCard.has(cid)) boardMsgsByCard.set(cid, []);
      boardMsgsByCard.get(cid).push(m);
    });

    SNAP_IDX = {
      itemsByUid,
      itemsByEpicAndId,
      itemsById,
      epicsById,
      decisionsByUid,
      cardsByEpic,
      boardMsgsByCard,
    };
    return SNAP_IDX;
  }

  function debounce(fn, waitMs) {
    let timer = null;
    const ms = typeof waitMs === "number" ? waitMs : 120;
    return function debounced(...args) {
      if (timer) clearTimeout(timer);
      timer = setTimeout(() => {
        timer = null;
        fn.apply(this, args);
      }, ms);
    };
  }

  function getLocalIdentity() {
    const b = (SNAP && SNAP.board) || {};
    const ident = b.local_identity || {};
    const handle = String(ident.handle || "owner").trim() || "owner";
    const role = String(ident.role || "leader").trim().toLowerCase() || "leader";
    return {
      uid: String(ident.uid || handle),
      handle,
      display_name: String(ident.display_name || handle),
      role,
      source: String(ident.source || "default"),
    };
  }

  function getLocalHandle() {
    return getLocalIdentity().handle;
  }

  function getActiveRepoId() {
    return String((RUNTIME && RUNTIME.repo_id) || (SNAP && SNAP.meta && SNAP.meta.repo_id) || "repo");
  }

  function formatTokensCompact(n) {
    const num = Number(n || 0);
    if (!Number.isFinite(num) || num <= 0) return "";
    if (num >= 1000000) return `${(num / 1000000).toFixed(2)}M tok`;
    if (num >= 1000) return `${(num / 1000).toFixed(1)}k tok`;
    return `${Math.round(num)} tok`;
  }

  function formatCostUsd(usd) {
    const num = Number(usd || 0);
    if (!Number.isFinite(num) || num <= 0) return "";
    if (num >= 1) return `$${num.toFixed(2)}`;
    if (num >= 0.01) return `$${num.toFixed(3)}`;
    return `$${num.toFixed(4)}`;
  }

  function formatWallClock(seconds) {
    const num = Number(seconds || 0);
    if (!Number.isFinite(num) || num <= 0) return "";
    if (num < 60) return `${Math.round(num)}s`;
    if (num < 3600) return `${Math.round(num / 60)}m`;
    return `${(num / 3600).toFixed(1)}h`;
  }

  function formatTelemetrySummary(tel) {
    if (!tel || typeof tel !== "object") return "";
    const tok = formatTokensCompact(tel.tokens != null ? tel.tokens : tel.total_tokens);
    const cost = formatCostUsd(tel.cost_usd != null ? tel.cost_usd : tel.total_cost_usd);
    const wall = formatWallClock(tel.wall_clock_seconds);
    return [tok, cost, wall].filter(Boolean).join(" · ");
  }

  const ACTIONABLE_BOARD_KINDS = new Set([
    "question",
    "request",
    "proposal",
    "escalation",
    "warning",
    "directive",
  ]);
  const INFO_BOARD_KINDS = new Set(["note", "handoff", "answer", "checkin"]);

  function isActionableBoardMessage(m) {
    if (!m || typeof m !== "object") return false;
    const kind = String(m.kind || "note").toLowerCase();
    const reasons = Array.isArray(m.attention_reasons) ? m.attention_reasons : [];
    if (ACTIONABLE_BOARD_KINDS.has(kind)) return true;
    if (INFO_BOARD_KINDS.has(kind) && !reasons.includes("escalation") && !reasons.includes("needs_human") && !m.needs_human) {
      return false;
    }
    return Boolean(m.needs_human || reasons.includes("escalation") || reasons.includes("needs_human"));
  }

  function getLocalReadAttKey() {
    return `eos_read_human_att:${getActiveRepoId()}`;
  }

  function getLocalReadAttSet() {
    if (!_HAS_WINDOW) return new Set();
    try {
      const raw = localStorage.getItem(getLocalReadAttKey());
      const arr = raw ? JSON.parse(raw) : [];
      return new Set(Array.isArray(arr) ? arr.map(String) : []);
    } catch (e) {
      return new Set();
    }
  }

  function addLocalReadAttIds(ids) {
    if (!_HAS_WINDOW) return;
    try {
      const cur = getLocalReadAttSet();
      (ids || []).forEach((id) => {
        if (id) cur.add(String(id));
      });
      const trimmed = Array.from(cur).slice(-400);
      localStorage.setItem(getLocalReadAttKey(), JSON.stringify(trimmed));
    } catch (e) {}
  }

  function getEffectiveHumanAttentionState() {
    const b = (SNAP && SNAP.board) || {};
    const rawItems = Array.isArray(b.human_attention_items) ? b.human_attention_items : [];
    const localRead = !RUNTIME.writable ? getLocalReadAttSet() : new Set();
    let effectiveUnread = 0;
    const items = rawItems.map((it) => {
      const serverUnread = Boolean(it && it.unread);
      const isUnread = RUNTIME.writable ? serverUnread : serverUnread && !localRead.has(String(it.id || ""));
      if (isUnread) effectiveUnread += 1;
      return { ...it, _effectiveUnread: isUnread };
    });
    if (RUNTIME.writable && typeof b.unread_human_count === "number" && b.unread_human_count > effectiveUnread) {
      effectiveUnread = Number(b.unread_human_count || 0);
    }
    return { items, unreadCount: effectiveUnread };
  }

  async function markHumanAttentionRead(itemIds, opts) {
    const options = opts || {};
    const ids = Array.isArray(itemIds) ? itemIds.filter(Boolean) : itemIds ? [itemIds] : [];
    if (RUNTIME.writable && RUNTIME.board_ack_api) {
      const ident = getLocalIdentity();
      const payload = { handle: ident.handle, uid: ident.uid };
      if (ids.length === 1 && !options.all) payload.up_to_id = ids[0];
      try {
        const { res, data } = await apiPostJson(RUNTIME.board_ack_api, payload);
        if (!res.ok) {
          if (!options.silent) showToast(data.message || t("board.mark_read_failed"), "error");
          return false;
        }
        if (data.board) SNAP.board = data.board;
        rebuildSnapIndex(SNAP);
        updateHeader();
        if (!options.skipRender && state.tab === "board") renderBoard();
        if (!options.silent) showToast(options.all ? t("board.marked_all_read") : t("board.marked_read"), "ok");
        return true;
      } catch (err) {
        if (!options.silent) showToast(t("board.ack_unreachable"), "error");
        return false;
      }
    }
    // Read-only mode fallback persisted in localStorage keyed by repo_id
    const b = (SNAP && SNAP.board) || {};
    const allIds = options.all
      ? (Array.isArray(b.human_attention_items) ? b.human_attention_items.map((x) => x.id).filter(Boolean) : [])
      : ids;
    addLocalReadAttIds(allIds);
    updateHeader();
    if (!options.skipRender && state.tab === "board") renderBoard();
    if (!options.silent) {
      showToast(options.all ? t("board.marked_all_read_local") : t("board.marked_read_local"), "info");
    }
    return true;
  }

  function isDesktopAlertsSupported() {
    return _HAS_WINDOW && typeof Notification !== "undefined";
  }

  function isDesktopAlertsActive() {
    return isDesktopAlertsSupported() && Notification.permission === "granted" && Boolean(state.desktopAlertsEnabled);
  }

  function getNotifiedEventsKey() {
    return `eos_notified_events:${getActiveRepoId()}`;
  }

  function getNotifiedEventsSet() {
    if (!_HAS_WINDOW) return new Set();
    try {
      const raw = localStorage.getItem(getNotifiedEventsKey());
      const arr = raw ? JSON.parse(raw) : [];
      return new Set(Array.isArray(arr) ? arr.map(String) : []);
    } catch (e) {
      return new Set();
    }
  }

  function recordNotifiedEventIds(ids) {
    if (!_HAS_WINDOW || !ids || !ids.length) return;
    try {
      const cur = getNotifiedEventsSet();
      ids.forEach((id) => {
        if (id) cur.add(String(id));
      });
      const trimmed = Array.from(cur).slice(-300);
      localStorage.setItem(getNotifiedEventsKey(), JSON.stringify(trimmed));
    } catch (e) {}
  }

  function collectDesktopAlertCandidates(snap) {
    const s = snap || {};
    const out = [];
    const b = s.board || {};
    const att = Array.isArray(b.human_attention_items) ? b.human_attention_items : [];
    att.forEach((m) => {
      if (m && m.id && m.unread && isActionableBoardMessage(m)) {
        out.push({
          eventId: `board_att:${m.id}`,
          title: t("alerts.decision_needed_title", { agent: m.from_agent || "agent" }),
          body: String(m.message || "").slice(0, 160),
          onClick: () => {
            setTab("board", true);
            openBoardMessageDrawer(m);
          },
        });
      }
    });
    const awaiting = (s.audit && Array.isArray(s.audit.awaiting_owner)) ? s.audit.awaiting_owner : [];
    awaiting.forEach((a) => {
      if (a && a.uid) {
        out.push({
          eventId: `awaiting:${a.uid}`,
          title: t("alerts.awaiting_decision_title", { card: a.id || a.uid }),
          body: `${a.title || ""}${a.question ? " — " + a.question : ""}`.slice(0, 160),
          onClick: () => openItemInspector(a.uid),
        });
      }
    });
    const sentinels = Array.isArray(s.sentinels) ? s.sentinels : [];
    sentinels.forEach((sn) => {
      const st = String((sn && sn.status) || "").toUpperCase();
      if (sn && sn.slug && (st === "READY" || st === "BLOCKED")) {
        out.push({
          eventId: `sentinel:${sn.slug}:${st}:${sn.updated_at_utc || ""}`,
          title: t("alerts.sentinel_title", { slug: sn.slug, status: st }),
          body: String(sn.error_summary || sn.notes || (st === "READY" ? t("alerts.sentinel_ready_body") : t("alerts.sentinel_blocked_body"))).slice(0, 160),
          onClick: () => setTab("board", true),
        });
      }
    });
    const ctrl = b.control || {};
    if (ctrl.paused) {
      out.push({
        eventId: `pause:${ctrl.pause_epoch || ctrl.paused_at || "paused"}`,
        title: t("alerts.metaswarm_paused_title"),
        body: String(ctrl.reason || t("alerts.metaswarm_paused_body")).slice(0, 160),
        onClick: () => setTab("board", true),
      });
    }
    const epics = Array.isArray(s.epics) ? s.epics : [];
    epics.forEach((e) => {
      const st = (e && e.status_summary) || {};
      const tot = Number(st.total || 0);
      const done = Number(st.done || 0) + Number(st.moved || 0);
      if (e && e.id && tot > 0 && done >= tot) {
        out.push({
          eventId: `epic100:${e.id}`,
          title: t("alerts.epic_complete_title", { epic: e.id }),
          body: String(e.title || t("alerts.epic_complete_body", { done, total: tot })).slice(0, 160),
          onClick: () => {
            state.epicsAutoFollow = false;
            state.selectedEpicId = e.id;
            state.selectedSpecKey = "master";
            setTab("epics", true);
          },
        });
      }
    });
    return out;
  }

  function seedCurrentDesktopAlertEvents(snap) {
    const candidates = collectDesktopAlertCandidates(snap);
    recordNotifiedEventIds(candidates.map((c) => c.eventId));
  }

  function checkAndFireDesktopAlerts(prevSnap, nextSnap) {
    if (!isDesktopAlertsActive()) return;
    const seen = getNotifiedEventsSet();
    const prevCandidates = prevSnap ? new Set(collectDesktopAlertCandidates(prevSnap).map((c) => c.eventId)) : new Set();
    const nextCandidates = collectDesktopAlertCandidates(nextSnap);
    const newlyFired = [];
    for (const item of nextCandidates) {
      if (seen.has(item.eventId)) continue;
      if (prevSnap && prevCandidates.has(item.eventId)) {
        newlyFired.push(item.eventId);
        continue;
      }
      try {
        const notif = new Notification(item.title, {
          body: item.body,
          tag: item.eventId,
        });
        notif.onclick = () => {
          try {
            if (_HAS_WINDOW && typeof window.focus === "function") window.focus();
            if (typeof item.onClick === "function") item.onClick();
            notif.close();
          } catch (e) {}
        };
      } catch (e) {}
      newlyFired.push(item.eventId);
    }
    recordNotifiedEventIds(newlyFired);
  }

  function syncAlertsToggleButton() {
    if (!_HAS_DOCUMENT) return;
    const btn = document.getElementById("alertsToggleBtn");
    if (!btn) return;
    if (!LIVE_API || !isDesktopAlertsSupported()) {
      btn.hidden = true;
      return;
    }
    btn.hidden = false;
    const active = isDesktopAlertsActive();
    btn.classList.toggle("btn-alerts-on", active);
    btn.setAttribute("aria-pressed", active ? "true" : "false");
    btn.textContent = active ? t("settings.alerts_on") : t("topbar.alerts");
    btn.title = active
      ? t("alerts.btn_title_on")
      : t("alerts.btn_title_off");
  }

  async function toggleDesktopAlerts() {
    if (!isDesktopAlertsSupported()) {
      showToast(t("alerts.unsupported"), "warn");
      return;
    }
    if (isDesktopAlertsActive()) {
      state.desktopAlertsEnabled = false;
      try { localStorage.setItem("eos-desktop-alerts", "0"); } catch (e) {}
      syncAlertsToggleButton();
      showToast(t("alerts.turned_off"), "info");
      return;
    }
    let perm = Notification.permission;
    if (perm === "default") {
      try {
        perm = await Notification.requestPermission();
      } catch (e) {
        perm = "denied";
      }
    }
    if (perm !== "granted") {
      state.desktopAlertsEnabled = false;
      try { localStorage.setItem("eos-desktop-alerts", "0"); } catch (e) {}
      syncAlertsToggleButton();
      showToast(t("alerts.permission_denied"), "warn");
      return;
    }
    seedCurrentDesktopAlertEvents(SNAP);
    state.desktopAlertsEnabled = true;
    try { localStorage.setItem("eos-desktop-alerts", "1"); } catch (e) {}
    syncAlertsToggleButton();
    showToast(t("alerts.enabled"), "ok");
  }

  function incrementFetchSeq() {
    fetchSeq += 1;
    return fetchSeq;
  }

  function getFetchSeq() {
    return fetchSeq;
  }

  function showServerRestartBanner(opts) {
    const o = opts && typeof opts === "object" ? opts : {};
    serverRestartFlagged = true;
    if (!_HAS_DOCUMENT) return;
    const banner = document.getElementById("serverRestartBanner");
    if (!banner) return;
    const titleEl = document.getElementById("serverRestartBannerTitle");
    const bodyEl = document.getElementById("serverRestartBannerBody");
    const reloadBtn = document.getElementById("serverReloadBtn");
    if (o.mode === "version_mismatch" && o.serverVersion) {
      if (state.dismissedReloadVersion === o.serverVersion) return;
      banner.dataset.reloadVersion = o.serverVersion;
      if (titleEl) titleEl.textContent = t("upgrade.reload_tab_title", { server: o.serverVersion });
      if (bodyEl) bodyEl.textContent = t("upgrade.reload_tab_body", { loaded: o.loadedVersion || INITIAL_EOS_VERSION || "?" });
      if (reloadBtn) reloadBtn.textContent = t("upgrade.reload_tab_btn");
    } else {
      banner.dataset.reloadVersion = "";
      if (titleEl) titleEl.textContent = t("toast.server_restarted_title");
      if (bodyEl) bodyEl.textContent = t("toast.server_restarted_body");
      if (reloadBtn) reloadBtn.textContent = t("toast.reload_dashboard");
    }
    banner.hidden = false;
  }

  function getRestartServerCommand() {
    let portFlag = "";
    if (_HAS_WINDOW && window.location && window.location.port) {
      portFlag = ` --port ${window.location.port}`;
    }
    const writeFlag = RUNTIME && RUNTIME.writable ? " --writable" : "";
    return `python3 eos/epic.py site serve${writeFlag}${portFlag}`;
  }

  function renderServerUpgradeBanner(svs) {
    if (!_HAS_DOCUMENT) return;
    const banner = document.getElementById("serverUpgradeBanner");
    if (!banner) return;
    if (!svs || (!svs.server_restart_required && !svs.assets_changed)) {
      banner.hidden = true;
      while (banner.firstChild) banner.removeChild(banner.firstChild);
      return;
    }
    const sig = `${svs.boot_version || ""}:${svs.disk_version || ""}:${svs.assets_changed ? 1 : 0}`;
    if (state.dismissedDiskUpgradeSig === sig) {
      banner.hidden = true;
      return;
    }
    while (banner.firstChild) banner.removeChild(banner.firstChild);
    const left = document.createElement("div");
    const titleEl = document.createElement("strong");
    titleEl.textContent = t("upgrade.banner_title");
    left.appendChild(titleEl);
    left.appendChild(document.createTextNode(" — "));
    const bodySpan = document.createElement("span");
    bodySpan.textContent = svs.server_restart_required
      ? t("upgrade.banner_body_versions", { boot: svs.boot_version || "?", disk: svs.disk_version || "?" })
      : t("upgrade.banner_body_assets");
    left.appendChild(bodySpan);
    left.appendChild(document.createTextNode(" "));
    const cmd = getRestartServerCommand();
    const codeEl = document.createElement("code");
    codeEl.className = "banner-cmd-code";
    codeEl.setAttribute("dir", "ltr");
    codeEl.textContent = cmd;
    left.appendChild(codeEl);

    const actions = document.createElement("div");
    actions.className = "banner-actions";
    const copyBtn = document.createElement("button");
    copyBtn.type = "button";
    copyBtn.className = "btn btn-primary btn-sm";
    copyBtn.id = "serverUpgradeCopyCmdBtn";
    copyBtn.dataset.copyText = cmd;
    copyBtn.textContent = t("upgrade.copy_restart_cmd");
    actions.appendChild(copyBtn);

    const dismissBtn = document.createElement("button");
    dismissBtn.type = "button";
    dismissBtn.className = "btn btn-sm btn-quiet";
    dismissBtn.setAttribute("aria-label", t("upgrade.dismiss_aria"));
    dismissBtn.textContent = "×";
    dismissBtn.addEventListener("click", () => {
      state.dismissedDiskUpgradeSig = sig;
      banner.hidden = true;
    });
    actions.appendChild(dismissBtn);

    banner.appendChild(left);
    banner.appendChild(actions);
    banner.hidden = false;
  }

  function renderUpstreamReleaseBanner(data) {
    if (!_HAS_DOCUMENT) return;
    const banner = document.getElementById("upstreamReleaseBanner");
    if (!banner) return;
    if (!data || !data.ok || !data.update_available || !data.latest_version) {
      banner.hidden = true;
      while (banner.firstChild) banner.removeChild(banner.firstChild);
      return;
    }
    const relTag = String(data.tag_name || data.latest_version);
    if (state.dismissedUpstreamTag === relTag) {
      banner.hidden = true;
      return;
    }
    while (banner.firstChild) banner.removeChild(banner.firstChild);
    const left = document.createElement("div");
    const titleEl = document.createElement("strong");
    titleEl.textContent = t("upgrade.upstream_title", { version: data.latest_version });
    left.appendChild(titleEl);
    left.appendChild(document.createTextNode(" — "));
    const bodySpan = document.createElement("span");
    bodySpan.textContent = t("upgrade.upstream_body", {
      current: data.current_version || INITIAL_EOS_VERSION || "?",
    });
    left.appendChild(bodySpan);
    const upgradeCmd = "pip install -U epic-operating-system";
    left.appendChild(document.createTextNode(" "));
    const codeEl = document.createElement("code");
    codeEl.className = "banner-cmd-code";
    codeEl.setAttribute("dir", "ltr");
    codeEl.textContent = upgradeCmd;
    left.appendChild(codeEl);

    const actions = document.createElement("div");
    actions.className = "banner-actions";
    const relUrl = safeUrl(data.release_url, "local_self");
    if (relUrl && relUrl.startsWith("https://github.com/novaspivack/eos/releases")) {
      const link = document.createElement("a");
      link.className = "btn btn-sm";
      link.href = relUrl;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = t("upgrade.upstream_notes");
      actions.appendChild(link);
    }
    const copyBtn = document.createElement("button");
    copyBtn.type = "button";
    copyBtn.className = "btn btn-primary btn-sm";
    copyBtn.id = "upstreamUpgradeCopyBtn";
    copyBtn.dataset.copyText = upgradeCmd;
    copyBtn.textContent = t("upgrade.copy_upgrade_cmd");
    actions.appendChild(copyBtn);

    const dismissBtn = document.createElement("button");
    dismissBtn.type = "button";
    dismissBtn.className = "btn btn-sm btn-quiet";
    dismissBtn.setAttribute("aria-label", t("upgrade.dismiss_aria"));
    dismissBtn.textContent = "×";
    dismissBtn.addEventListener("click", () => {
      state.dismissedUpstreamTag = relTag;
      banner.hidden = true;
    });
    actions.appendChild(dismissBtn);

    banner.appendChild(left);
    banner.appendChild(actions);
    banner.hidden = false;
  }

  function handleServerVersionPayload(payload) {
    if (!payload || typeof payload !== "object") return;
    const svs = payload.server_version_status && typeof payload.server_version_status === "object"
      ? payload.server_version_status
      : null;
    if (svs) {
      state.serverVersionStatus = svs;
      renderServerUpgradeBanner(svs);
    }
    const srvVer = String(
      payload.eos_version || (payload.meta && payload.meta.eos_version) || ""
    ).trim();
    if (INITIAL_EOS_VERSION && srvVer && srvVer !== INITIAL_EOS_VERSION) {
      showServerRestartBanner({
        mode: "version_mismatch",
        loadedVersion: INITIAL_EOS_VERSION,
        serverVersion: srvVer,
      });
    }
  }

  function isUpstreamUpdateOptIn() {
    return Boolean(state.upstreamUpdateOptIn);
  }

  function setUpstreamUpdateOptIn(enabled) {
    state.upstreamUpdateOptIn = Boolean(enabled);
    try {
      localStorage.setItem("eos-check-updates-opt-in", state.upstreamUpdateOptIn ? "1" : "0");
    } catch (e) {}
    return state.upstreamUpdateOptIn;
  }

  async function checkUpstreamUpdates(opts) {
    const o = opts && typeof opts === "object" ? opts : {};
    if (!RUNTIME || !RUNTIME.check_updates_api) {
      return { ok: false, writable_required: true };
    }
    state.upstreamUpdateLoading = true;
    try {
      const { res, data } = await apiPostJson(RUNTIME.check_updates_api, { force: Boolean(o.force) });
      state.upstreamUpdateResult = data || null;
      if (res && res.ok && data && data.ok && data.update_available) {
        renderUpstreamReleaseBanner(data);
      }
      return data || { ok: false, offline: true };
    } catch (_err) {
      const fallback = { ok: false, offline: true };
      state.upstreamUpdateResult = fallback;
      return fallback;
    } finally {
      state.upstreamUpdateLoading = false;
    }
  }

  function checkResponseBootAndCsrf(res, data) {
    if (!res) return;
    const bootHdr = res.headers && typeof res.headers.get === "function" ? res.headers.get("X-EOS-Boot-Id") : null;
    if (bootHdr) {
      if (knownBootId && bootHdr !== knownBootId) {
        showServerRestartBanner();
      }
      knownBootId = bootHdr;
    }
    if (res.status === 403 && data && data.error === "invalid_csrf") {
      showServerRestartBanner();
    }
  }

  async function apiPostJson(url, payload) {
    incrementFetchSeq();
    const res = await fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-EOS-CSRF": RUNTIME.csrf_token || "",
      },
      body: JSON.stringify(payload || {}),
    });
    let data = {};
    try {
      data = await res.json();
    } catch (e) {
      data = {};
    }
    checkResponseBootAndCsrf(res, data);
    if (res && res.ok) {
      broadcastSyncEvent("data-mutated", { url: String(url || "") });
    }
    return { res, data };
  }

  const DOC_CACHE_MAX = 64;

  async function loadDocMarkdown(selector) {
    if (!selector || !RUNTIME.doc_api) return null;
    const hashPrefix = (SNAP.meta && SNAP.meta.snapshot_hash) || "";
    const cacheKey = `${hashPrefix}:${selector.uid || selector.path || ""}`;
    if (docCache.has(cacheKey)) {
      const cachedDoc = docCache.get(cacheKey);
      docCache.delete(cacheKey);
      docCache.set(cacheKey, cachedDoc);
      return cachedDoc;
    }
    const params = [];
    if (selector.uid) params.push(`uid=${encodeURIComponent(selector.uid)}`);
    if (selector.path) params.push(`path=${encodeURIComponent(selector.path)}`);
    const param = params.join("&");
    try {
      const res = await fetch(`${RUNTIME.doc_api}?${param}`, { cache: "no-store" });
      const data = await res.json();
      checkResponseBootAndCsrf(res, data);
      if (res.ok && data && typeof data.markdown === "string") {
        if (docCache.has(cacheKey)) {
          docCache.delete(cacheKey);
        } else if (docCache.size >= DOC_CACHE_MAX) {
          const oldestKey = docCache.keys().next().value;
          if (oldestKey !== undefined) docCache.delete(oldestKey);
        }
        docCache.set(cacheKey, data);
        return data;
      }
    } catch (e) {}
    return null;
  }

  // --- Utilities ---
  let dagCleanup = null;

  function stopDagRuntime() {
    if (typeof dagCleanup === "function") {
      try { dagCleanup(); } catch (e) {}
      dagCleanup = null;
    }
  }

  function esc(str) {
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function resolveTrustTier(source) {
    if (typeof source === "string") {
      const s = source.trim().toLowerCase();
      return s || "local_self";
    }
    if (source && typeof source === "object") {
      const raw = source.trust_tier != null ? source.trust_tier : source.trustTier;
      if (typeof raw === "string" && raw.trim()) {
        return raw.trim().toLowerCase();
      }
    }
    return "local_self";
  }

  function _normalizePosixPath(p) {
    return String(p || "").replace(/\\/g, "/").replace(/\/+/g, "/");
  }

  function _hasDotDotSegment(p) {
    const hasDotDot = (val) => _normalizePosixPath(val).split("/").some((seg) => seg === "..");
    if (hasDotDot(p)) return true;
    try {
      const decoded = decodeURIComponent(String(p || ""));
      if (hasDotDot(decoded)) return true;
    } catch (e) {
      return true;
    }
    return false;
  }

  function isPathWithinRepoRoot(targetPath, repoRoot) {
    const raw = String(targetPath || "").trim();
    if (!raw || raw.includes("\0")) return false;
    if (_hasDotDotSegment(raw)) return false;
    const normTarget = _normalizePosixPath(raw).replace(/\/+$/, "") || "/";
    if (!repoRoot) return true;
    const rawRoot = String(repoRoot || "").trim();
    if (!rawRoot || rawRoot.includes("\0") || _hasDotDotSegment(rawRoot)) return false;
    const normRoot = _normalizePosixPath(rawRoot).replace(/\/+$/, "") || "/";
    if (!normTarget.startsWith("/")) return true;
    if (normRoot === "/") return true;
    return normTarget === normRoot || normTarget.startsWith(normRoot + "/");
  }

  function safeCursorFileUri(item, repoRoot) {
    if (!item || !item.path) return "";
    if (resolveTrustTier(item) !== "local_self") return "";
    const effectiveRoot = repoRoot !== undefined ? repoRoot : (SNAP && SNAP.meta && SNAP.meta.repo_root) || "";
    if (!isPathWithinRepoRoot(item.path, effectiveRoot)) return "";
    let cleanPath = _normalizePosixPath(String(item.path).trim());
    if (!cleanPath.startsWith("/")) {
      if (effectiveRoot) {
        const normRoot = _normalizePosixPath(String(effectiveRoot).trim()).replace(/\/+$/, "");
        cleanPath = normRoot + "/" + cleanPath;
      } else {
        cleanPath = "/" + cleanPath;
      }
    }
    return "cursor://file" + encodeURI(cleanPath);
  }

  function safeUrl(url, opts) {
    const trimmed = String(url || "").replace(/[\u0000-\u001f\u007f]/g, "").trim();
    if (!trimmed) return "";
    const trustTier = resolveTrustTier(opts);
    if (/^file:/i.test(trimmed)) {
      return trustTier === "local_self" ? trimmed : "";
    }
    if (/^(https?:|mailto:|#)/i.test(trimmed)) return trimmed;
    return "";
  }

  function inlineMd(raw, opts) {
    let s = esc(raw);
    s = s.replace(/`([^`]+)`/g, "<code>$1</code>");
    s = s.replace(/\[([^\]]+)\]\(([^)]+)\)/g, (_, label, href) => {
      const clean = safeUrl(href.replace(/&amp;/g, "&"), opts);
      if (!clean) return label;
      const target = /^https?:/i.test(clean) ? ' target="_blank" rel="noopener noreferrer"' : "";
      return `<a href="${esc(clean)}"${target}>${label}</a>`;
    });
    s = s.replace(/(^|[\s(])(https?:\/\/[^\s<)]+)/g, (_, pre, href) => {
      const clean = safeUrl(href.replace(/&amp;/g, "&"), opts);
      if (!clean) return `${pre}${href}`;
      return `${pre}<a href="${esc(clean)}" target="_blank" rel="noopener noreferrer">${href}</a>`;
    });
    s = s.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    s = s.replace(/(^|[^*])\*([^*]+)\*/g, "$1<em>$2</em>");
    return s;
  }

  function renderMarkdown(md, opts) {
    if (!md) return `<p class="empty-state">${esc(t("common.no_content"))}</p>`;
    const lines = String(md).replace(/\r\n/g, "\n").split("\n");
    let i = 0;
    if (lines[0] && lines[0].trim() === "---") {
      let j = 1;
      while (j < lines.length && lines[j].trim() !== "---") j++;
      if (j < lines.length) i = j + 1;
    }
    const out = [];
    let inList = null;
    function closeList() {
      if (inList) {
        out.push(`</${inList}>`);
        inList = null;
      }
    }
    while (i < lines.length) {
      const line = lines[i];
      const trimmed = line.trim();
      if (!trimmed) {
        closeList();
        i++;
        continue;
      }
      if (trimmed.startsWith("```") || trimmed.startsWith("~~~")) {
        closeList();
        const fence = trimmed.slice(0, 3);
        const codeLines = [];
        i++;
        while (i < lines.length && !lines[i].trim().startsWith(fence)) {
          codeLines.push(lines[i]);
          i++;
        }
        i++;
        out.push(`<pre><code>${esc(codeLines.join("\n"))}</code></pre>`);
        continue;
      }
      if (/^---+$/.test(trimmed)) {
        closeList();
        out.push("<hr>");
        i++;
        continue;
      }
      const hm = line.match(/^(#{1,4})\s+(.+)$/);
      if (hm) {
        closeList();
        const lvl = hm[1].length;
        out.push(`<h${lvl}>${inlineMd(hm[2], opts)}</h${lvl}>`);
        i++;
        continue;
      }
      if (trimmed.startsWith(">")) {
        closeList();
        const qLines = [];
        while (i < lines.length && lines[i].trim().startsWith(">")) {
          qLines.push(lines[i].trim().replace(/^>\s?/, ""));
          i++;
        }
        out.push(`<blockquote>${qLines.map((ql) => inlineMd(ql, opts)).join("<br>")}</blockquote>`);
        continue;
      }
      if (line.includes("|") && i + 1 < lines.length && /^\s*\|?\s*:?-{2,}:?/.test(lines[i + 1])) {
        closeList();
        const splitRow = (r) => r.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map((c) => c.trim());
        const headers = splitRow(line);
        i += 2;
        const rows = [];
        while (i < lines.length && lines[i].includes("|") && lines[i].trim()) {
          rows.push(splitRow(lines[i]));
          i++;
        }
        const colCls = headers.map((h) => {
          const clean = h.replace(/[`*_]/g, "").trim();
          if (/^(#|id|card\s*id|epic|epic\s*id|gate|stage|status|prio|priority|slot|version)$/i.test(clean)) return ' class="md-col-id"';
          if (/tags?/i.test(clean)) return ' class="md-col-tags"';
          return "";
        });
        out.push(
          "<table><thead><tr>" +
            headers.map((h, idx) => `<th${colCls[idx]}>${inlineMd(h, opts)}</th>`).join("") +
            "</tr></thead><tbody>" +
            rows.map((r) => "<tr>" + headers.map((_, idx) => `<td${colCls[idx]}>${inlineMd(r[idx] || "", opts)}</td>`).join("") + "</tr>").join("") +
            "</tbody></table>"
        );
        continue;
      }
      const ulm = line.match(/^\s*[-*+]\s+(.+)$/);
      if (ulm) {
        if (inList !== "ul") {
          closeList();
          inList = "ul";
          out.push("<ul>");
        }
        out.push(`<li>${inlineMd(ulm[1], opts)}</li>`);
        i++;
        continue;
      }
      const olm = line.match(/^\s*\d+\.\s+(.+)$/);
      if (olm) {
        if (inList !== "ol") {
          closeList();
          inList = "ol";
          out.push("<ol>");
        }
        out.push(`<li>${inlineMd(ulm ? ulm[1] : olm[1], opts)}</li>`);
        i++;
        continue;
      }
      closeList();
      const pLines = [];
      while (
        i < lines.length &&
        lines[i].trim() &&
        !lines[i].trim().startsWith("```") &&
        !/^#{1,4}\s/.test(lines[i]) &&
        !/^\s*[-*+]\s/.test(lines[i]) &&
        !/^\s*\d+\.\s/.test(lines[i]) &&
        !lines[i].trim().startsWith(">")
      ) {
        pLines.push(lines[i]);
        i++;
      }
      out.push(`<p>${inlineMd(pLines.join(" "), opts)}</p>`);
    }
    closeList();
    return out.join("\n");
  }

  function showToast(message, kind, opts) {
    const stack = document.getElementById("toastStack");
    if (!stack) return;
    const options = opts && typeof opts === "object" ? opts : {};
    const node = document.createElement("div");
    node.className = `toast toast-${kind || "ok"}`;
    const actionHtml = options.actionLabel
      ? `<button type="button" class="btn btn-sm btn-primary toast-action-btn">${esc(options.actionLabel)}</button>`
      : "";
    node.innerHTML = `<span style="flex:1">${esc(message)}</span><span style="display:flex;gap:6px;align-items:center;flex-shrink:0">${actionHtml}<button type="button" class="btn btn-sm toast-close-btn" aria-label="${esc(t("common.dismiss"))}">×</button></span>`;
    const actionBtn = node.querySelector(".toast-action-btn");
    if (actionBtn && typeof options.onAction === "function") {
      actionBtn.addEventListener("click", async () => {
        actionBtn.disabled = true;
        try {
          await options.onAction();
        } finally {
          if (node.parentNode) node.remove();
        }
      });
    }
    node.querySelector(".toast-close-btn").addEventListener("click", () => node.remove());
    stack.appendChild(node);
    setTimeout(() => {
      if (node.parentNode) node.remove();
    }, options.actionLabel ? 10000 : 5500);
  }

  function statusLabel(st) {
    const map = {
      claimed: "status.claimed",
      held: "status.held",
      ready: "status.ready",
      waiting_deps: "status.waiting_deps",
      in_progress: "status.in_progress",
      blocked: "status.blocked",
      done: "status.done",
      deferred: "status.deferred",
      moved: "status.moved",
      dropped: "status.dropped",
      todo: "status.todo",
      active: "status.active",
      complete: "status.complete",
      pending: "status.pending",
    };
    const key = map[st];
    if (key) return t(key);
    return st || t("status.open");
  }

  function statusColor(st) {
    const map = {
      claimed: "#06b6d4",
      held: "#f59e0b",
      ready: "#059669",
      in_progress: "#06b6d4",
      blocked: "#dc2626",
      done: "#10b981",
      deferred: "#d97706",
      waiting_deps: "#64748b",
      moved: "#64748b",
      dropped: "#94a3b8",
    };
    return map[st] || "#64748b";
  }

  function pillClass(st) {
    const known = ["claimed", "held", "ready", "in_progress", "blocked", "deferred", "waiting_deps", "done", "complete", "moved", "dropped", "attention"];
    return known.includes(st) ? `pill-${st}` : "";
  }

  function itemByUid(uid) {
    if (SNAP_IDX.itemsByUid.has(uid)) return SNAP_IDX.itemsByUid.get(uid);
    return (SNAP.items || []).find((it) => it.uid === uid) || null;
  }

  function decisionByUid(uid) {
    if (SNAP_IDX.decisionsByUid.has(uid)) return SNAP_IDX.decisionsByUid.get(uid);
    return (SNAP.decisions || []).find((d) => d.uid === uid || d.id === uid) || null;
  }

  function matchesQuery(text, q) {
    if (!q) return true;
    const hay = String(text || "").toLowerCase();
    return q
      .toLowerCase()
      .split(/\s+/)
      .filter(Boolean)
      .every((tok) => hay.includes(tok));
  }

  function naturalCmp(a, b) {
    if (typeof NATURAL_COLLATOR !== "undefined") {
      return NATURAL_COLLATOR.compare(String(a || ""), String(b || ""));
    }
    return String(a || "").localeCompare(String(b || ""), undefined, { numeric: true, sensitivity: "base" });
  }

  function epicNumOf(obj) {
    if (!obj) return 0;
    if (typeof obj.epic_num === "number" && obj.epic_num > 0) return obj.epic_num;
    const src = `${obj.epic_id || ""} ${obj.id || ""} ${obj.rel_path || ""} ${obj.label || ""}`;
    const m = src.match(/EPIC_(\d+)/i);
    return m ? parseInt(m[1], 10) : 0;
  }

  function _easternOffsetMinutes(year, month, day, hour, minute, second) {
    try {
      if (typeof Intl !== "undefined" && typeof Intl.DateTimeFormat === "function") {
        const probeUtc = Date.UTC(year, month - 1, day, hour + 5, minute, second);
        const parts = new Intl.DateTimeFormat("en-US", {
          timeZone: "America/New_York",
          year: "numeric",
          month: "2-digit",
          day: "2-digit",
          hour: "2-digit",
          minute: "2-digit",
          second: "2-digit",
          hour12: false,
        }).formatToParts(new Date(probeUtc));
        const map = {};
        for (let i = 0; i < parts.length; i += 1) {
          map[parts[i].type] = parts[i].value;
        }
        const nyH = Number(map.hour === "24" ? 0 : map.hour);
        const nyAsUtc = Date.UTC(
          Number(map.year),
          Number(map.month) - 1,
          Number(map.day),
          nyH,
          Number(map.minute),
          Number(map.second)
        );
        const diffMin = Math.round((nyAsUtc - probeUtc) / 60000);
        if (diffMin === -300 || diffMin === -240) return diffMin;
      }
    } catch (_err) {}
    if (month > 3 && month < 11) return -240;
    if (month < 3 || month > 11) return -300;
    if (month === 3) {
      const mar1Dow = new Date(Date.UTC(year, 2, 1)).getUTCDay();
      const secondSun = 1 + ((7 - mar1Dow) % 7) + 7;
      return day > secondSun || (day === secondSun && hour >= 2) ? -240 : -300;
    }
    const nov1Dow = new Date(Date.UTC(year, 10, 1)).getUTCDay();
    const firstSun = 1 + ((7 - nov1Dow) % 7);
    return day < firstSun || (day === firstSun && hour < 2) ? -240 : -300;
  }

  function parseRecencyEpochMs(ts) {
    if (typeof ts === "number") {
      return Number.isFinite(ts) && ts > 0 ? ts : 0;
    }
    const s = String(ts || "").trim();
    if (!s) return 0;

    // 1. Explicit ISO timezone (Z or +/-HH:MM or +/-HHMM)
    const tzMatch = s.match(
      /^(\d{4}-\d{2}-\d{2})[T\s](\d{1,2}):(\d{2})(?::(\d{2})(?:\.(\d{1,6}))?)?\s*(Z|[+-]\d{2}:?\d{2})$/i
    );
    if (tzMatch) {
      const hh = tzMatch[2].padStart(2, "0");
      const ss = tzMatch[4] || "00";
      const frac = tzMatch[5] ? `.${tzMatch[5].slice(0, 3)}` : "";
      let tz = tzMatch[6].toUpperCase();
      if (tz !== "Z" && !tz.includes(":")) {
        tz = `${tz.slice(0, 3)}:${tz.slice(3)}`;
      }
      const parsed = Date.parse(`${tzMatch[1]}T${hh}:${tzMatch[3]}:${ss}${frac}${tz}`);
      return Number.isFinite(parsed) ? parsed : 0;
    }

    // 2. Explicit ET / EST / EDT / UTC / GMT suffix (DST-aware America/New_York for ET)
    const namedTzMatch = s.match(
      /^(\d{4}-\d{2}-\d{2})[T\s](\d{1,2}):(\d{2})(?::(\d{2}))?(?:\.\d+)?\s*(ET|EST|EDT|UTC|GMT)$/i
    );
    if (namedTzMatch) {
      const dayParts = namedTzMatch[1].split("-").map(Number);
      const y = dayParts[0];
      const mo = dayParts[1];
      const d = dayParts[2];
      const hh = Number(namedTzMatch[2]);
      const mm = Number(namedTzMatch[3]);
      const ss = Number(namedTzMatch[4] || 0);
      const tok = namedTzMatch[5].toUpperCase();
      if (tok === "UTC" || tok === "GMT") {
        const ms = Date.UTC(y, mo - 1, d, hh, mm, ss);
        return Number.isFinite(ms) ? ms : 0;
      }
      const offsetMin =
        tok === "EDT" ? -240 : tok === "EST" ? -300 : _easternOffsetMinutes(y, mo, d, hh, mm, ss);
      const ms = Date.UTC(y, mo - 1, d, hh, mm, ss) - offsetMin * 60000;
      return Number.isFinite(ms) ? ms : 0;
    }

    // 3. Naive YYYY-MM-DD HH:MM[:SS] (local timezone, consistent with streams.py local mtime)
    const localMatch = s.match(
      /^(\d{4})-(\d{2})-(\d{2})(?:[T\s](\d{1,2}):(\d{2})(?::(\d{2}))?(?:\.\d+)?)?$/
    );
    if (localMatch) {
      const y = Number(localMatch[1]);
      const mo = Number(localMatch[2]);
      const d = Number(localMatch[3]);
      const hh = Number(localMatch[4] || 0);
      const mm = Number(localMatch[5] || 0);
      const ss = Number(localMatch[6] || 0);
      const ms = new Date(y, mo - 1, d, hh, mm, ss).getTime();
      return Number.isFinite(ms) ? ms : 0;
    }

    const fallback = Date.parse(s);
    return Number.isFinite(fallback) ? fallback : 0;
  }

  function compareDates(daRaw, dbRaw, dir, tieA, tieB) {
    const da = String(daRaw || "").trim();
    const db = String(dbRaw || "").trim();
    const hasA = Boolean(da);
    const hasB = Boolean(db);
    // Undated entries always sink to the bottom in both newest and oldest views.
    if (hasA !== hasB) return hasA ? -1 : 1;
    if (hasA && hasB && da !== db) {
      const ma = parseRecencyEpochMs(da);
      const mb = parseRecencyEpochMs(db);
      if (ma && mb && ma !== mb) {
        return dir === "asc" ? ma - mb : mb - ma;
      }
      return dir === "asc" ? da.localeCompare(db) : db.localeCompare(da);
    }
    const numA = typeof tieA === "object" && tieA !== null ? (tieA.num || 0) : 0;
    const numB = typeof tieB === "object" && tieB !== null ? (tieB.num || 0) : 0;
    if (numA !== numB) {
      return dir === "asc" ? numA - numB : numB - numA;
    }
    const keyA = typeof tieA === "object" && tieA !== null ? (tieA.key || "") : String(tieA || "");
    const keyB = typeof tieB === "object" && tieB !== null ? (tieB.key || "") : String(tieB || "");
    return dir === "asc" ? naturalCmp(keyA, keyB) : naturalCmp(keyB, keyA);
  }

  function epicMatchesStatusFilter(epic, filterKey) {
    const f = String(filterKey || "all").toLowerCase();
    if (!f || f === "all") return true;
    const h = String((epic && epic.health) || "").toLowerCase();
    if (f === "open") return h === "active" || h === "attention" || h === "todo";
    if (f === "attention") return h === "attention";
    if (f === "complete") return h === "complete";
    if (f === "deferred") return h === "deferred";
    return h === f;
  }

  function formatTimestamp(ts) {
    const s = String(ts || "").trim();
    if (!s) return "";
    if (s.endsWith(" 00:00")) return s.slice(0, 10);
    return s.slice(0, 16);
  }

  function getSortedEpics(list, mode) {
    const healthRank = { attention: 0, active: 1, todo: 2, deferred: 3, complete: 4 };
    const liveSet = mode === "active" && typeof collectLiveSwarmContext === "function"
      ? collectLiveSwarmContext(typeof SNAP !== "undefined" ? SNAP : {}, typeof state !== "undefined" && state ? state.worktreesData : null).liveSwarmEpics
      : null;
    return (list || []).slice().sort((a, b) => {
      const da = String(a.updated_at || a.last_checkpoint || "");
      const db = String(b.updated_at || b.last_checkpoint || "");
      const na = epicNumOf(a);
      const nb = epicNumOf(b);
      if (mode === "oldest" || mode === "num_asc") {
        if (na !== nb) return na - nb;
        return compareDates(da, db, "asc", a.id, b.id);
      }
      if (mode === "updated") {
        return compareDates(da, db, "desc", { num: na, key: a.id }, { num: nb, key: b.id });
      }
      if (mode === "active") {
        const lsA = liveSet && liveSet.has(a.id) ? 0 : 1;
        const lsB = liveSet && liveSet.has(b.id) ? 0 : 1;
        if (lsA !== lsB) return lsA - lsB;
        const ha = healthRank[a.health] != null ? healthRank[a.health] : 9;
        const hb = healthRank[b.health] != null ? healthRank[b.health] : 9;
        return (ha - hb) || (nb - na) || compareDates(da, db, "desc", a.id, b.id);
      }
      // Default: "newest" / "num_desc" — highest Epic # first (monotonic newest-created order)
      if (nb !== na) return nb - na;
      return compareDates(da, db, "desc", a.id, b.id);
    });
  }

  // --- Queue Comparator & API Helpers ---
  const QUEUE_STAGES = [
    "S1", "S2", "S3", "S4", "S5", "S6", "S7", "X", "Z", "D", "COND",
    "BUG", "PAP", "CRM", "IDE", "WCH", "NOT",
  ];

  function naturalKeyParts(s) {
    return String(s || "")
      .split(/(\d+)/)
      .map((tok) => (/^\d+$/.test(tok) ? parseInt(tok, 10) : tok.toLowerCase()));
  }

  function compareNaturalKey(a, b) {
    const pa = naturalKeyParts(a);
    const pb = naturalKeyParts(b);
    const n = Math.min(pa.length, pb.length);
    for (let i = 0; i < n; i++) {
      const xa = pa[i];
      const xb = pb[i];
      if (xa === xb) continue;
      if (typeof xa === "number" && typeof xb === "number") return xa - xb;
      if (typeof xa === "string" && typeof xb === "string") return xa < xb ? -1 : 1;
      return String(xa) < String(xb) ? -1 : 1;
    }
    return pa.length - pb.length;
  }

  function _parseCardPriority(card) {
    const raw = card && card.priority;
    if (typeof raw === "number" && Number.isFinite(raw)) return raw;
    if (typeof raw === "string" && /^-?\d+$/.test(raw.trim())) return parseInt(raw.trim(), 10);
    return null;
  }

  function cardQueueSortKey(card) {
    const prio = _parseCardPriority(card);
    const prioOrInf = prio !== null ? prio : Infinity;
    const kind = String((card && (card.kind || card.card_kind)) || "").trim().toLowerCase();
    const stage = String((card && card.stage) || "").trim().toUpperCase();
    const sev = String((card && card.severity) || "").trim().toUpperCase();
    const cardId = String((card && card.id) || "");
    const tags = Array.isArray(card && card.tags) ? card.tags : [];
    const isBug =
      Boolean(card && card.is_bug) ||
      kind === "bug" ||
      stage === "BUG" ||
      cardId.toUpperCase().startsWith("BUG-") ||
      tags.some((t) => String(t).trim().toLowerCase() === "bug");
    let effSev = sev;
    if (!effSev && isBug) {
      for (const t of tags) {
        const tu = String(t).trim().toUpperCase();
        if (["P0", "P1", "P2", "P3"].includes(tu)) {
          effSev = tu;
          break;
        }
      }
    }
    const p0Rank = isBug && effSev === "P0" ? 0 : 1;
    const st = QUEUE_STAGES.includes(stage) ? stage : cardId.split("-", 1)[0];
    const stageRank = QUEUE_STAGES.includes(st) ? QUEUE_STAGES.indexOf(st) : QUEUE_STAGES.length;
    return [prioOrInf, p0Rank, stageRank, cardId];
  }

  function compareQueueCards(a, b) {
    const ka = cardQueueSortKey(a);
    const kb = cardQueueSortKey(b);
    if (ka[0] !== kb[0]) return ka[0] - kb[0];
    if (ka[1] !== kb[1]) return ka[1] - kb[1];
    if (ka[2] !== kb[2]) return ka[2] - kb[2];
    const idCmp = compareNaturalKey(ka[3], kb[3]);
    if (idCmp !== 0) return idCmp;
    return compareNaturalKey((a && a.epic_id) || "", (b && b.epic_id) || "");
  }

  function findPriorityTies(items) {
    const buckets = new Map();
    for (const it of items || []) {
      if (!it || it.item_kind !== "card" || it.status !== "todo") continue;
      const prio = _parseCardPriority(it);
      if (prio === null) continue;
      const key = `${it.epic_id || ""}|${prio}`;
      if (!buckets.has(key)) buckets.set(key, []);
      buckets.get(key).push(it.uid || `${it.epic_id || ""}/${it.id || ""}`);
    }
    const tied = new Set();
    for (const uids of buckets.values()) {
      if (uids.length >= 2) {
        for (const uid of uids) tied.add(uid);
      }
    }
    return tied;
  }

  function getExpectedQueueRev(epicId) {
    if (!epicId) return null;
    if (state.epicQueueRevs && state.epicQueueRevs[epicId]) {
      return state.epicQueueRevs[epicId];
    }
    const ep = (SNAP.epics || []).find((e) => e.id === epicId);
    if (ep && ep.queue_rev) return ep.queue_rev;
    if (SNAP.board && SNAP.board.queue_revs && SNAP.board.queue_revs[epicId]) {
      return SNAP.board.queue_revs[epicId];
    }
    return null;
  }

  function syncQueueRevsFromSnapshot(snap) {
    if (!snap || !Array.isArray(snap.epics)) return;
    if (!state.epicQueueRevs) state.epicQueueRevs = {};
    for (const ep of snap.epics) {
      if (ep && ep.id && ep.queue_rev) {
        state.epicQueueRevs[ep.id] = ep.queue_rev;
      }
    }
  }

  function handleBlockedByOpenDeps(epicId, blockedDeps) {
    if (!Array.isArray(blockedDeps) || !blockedDeps.length) return;
    const first = blockedDeps[0];
    const depIds = Array.from(new Set(blockedDeps.map((d) => d.dep_id).filter(Boolean)));
    const label = depIds.length === 1
      ? t("toast.elevate_one_prereq", { dep: depIds[0] })
      : t("toast.elevate_many_prereqs", { count: depIds.length });
    const detail =
      blockedDeps.length === 1
        ? t("toast.blocked_by_one_dep", {
            card: first.card_id,
            dep: first.dep_id,
            title: first.dep_title ? ` (${first.dep_title})` : "",
          })
        : t("toast.blocked_by_many_deps", {
            card: first.card_id,
            count: blockedDeps.length,
            deps: depIds.join(", "),
          });
    showToast(detail, "warn", {
      actionLabel: label,
      onAction: async () => {
        const epicTodos = sortKanbanItems(
          (SNAP.items || []).filter(
            (it) =>
              it.item_kind === "card" &&
              it.epic_id === epicId &&
              !it.claimed &&
              ["todo", "deferred", "blocked"].includes(it.status)
          )
        ).map((it) => it.id);
        let nextOrder = epicTodos.filter((id) => !depIds.includes(id));
        const anchorIdx = nextOrder.indexOf(first.card_id);
        if (anchorIdx !== -1) {
          nextOrder.splice(anchorIdx, 0, ...depIds);
        } else {
          nextOrder = [...depIds, ...nextOrder];
        }
        await reorderCardsRequest({
          epic_id: epicId,
          dragged_card_id: depIds[0],
          ordered_card_ids: nextOrder,
          expected_queue_rev: getExpectedQueueRev(epicId),
        });
      },
    });
  }

  async function _applyControlResponse(data, epicIdFallback) {
    const result = data && data.result ? data.result : data;
    const targetEpic = (result && result.epic_id) || epicIdFallback;
    state.worktreesRepo = null;
    state.worktreesError = "";
    state.finopsRepo = null;
    state.finopsError = "";
    state.wakeTriggersRepo = null;
    state.wakeTriggersError = "";
    if (data && data.snapshot) {
      SNAP = data.snapshot;
      rebuildSnapIndex(SNAP);
      syncQueueRevsFromSnapshot(SNAP);
      updateHeader();
      renderActiveTab();
    } else if (LIVE_API) {
      await refreshSnapshot(true);
    }
    if (result && result.queue_rev && targetEpic) {
      state.epicQueueRevs[targetEpic] = result.queue_rev;
    }
    showToast((result && result.message) || t("toast.updated_eos_state"), "ok");
    if (result && Array.isArray(result.overlap_warnings) && result.overlap_warnings.length) {
      showToast(result.overlap_warnings.join(" "), "warn");
    }
    if (result && Array.isArray(result.blocked_by_open_deps) && result.blocked_by_open_deps.length && targetEpic) {
      handleBlockedByOpenDeps(targetEpic, result.blocked_by_open_deps);
    }
    return result || { ok: true };
  }

  async function reorderCardsRequest(payload) {
    if (!RUNTIME.writable) {
      showToast(t("toast.readonly_restart"), "warn");
      return null;
    }
    const endpoint = RUNTIME.reorder_api || "/api/card/reorder";
    try {
      const { res, data } = await apiPostJson(endpoint, payload);
      if (res.status === 404 && RUNTIME.action_api) {
        return await executeControlAction("reorder_cards", payload);
      }
      if (!res.ok) {
        if (res.status === 409 && data.error === "queue_rev_conflict") {
          showToast(data.message || t("toast.queue_conflict"), "warn");
          if (data.snapshot) {
            SNAP = data.snapshot;
            rebuildSnapIndex(SNAP);
            syncQueueRevsFromSnapshot(SNAP);
            updateHeader();
            renderActiveTab();
          } else {
            await refreshSnapshot(true);
          }
        } else if (res.status === 409 && data.error === "card_claimed_by_agent") {
          showToast(data.message || t("toast.card_claimed_locked"), "warn");
        } else {
          showToast(data.message || data.error || t("toast.reorder_failed"), "error");
        }
        return null;
      }
      return await _applyControlResponse(data, payload && payload.epic_id);
    } catch (err) {
      showToast(t("toast.server_unreachable"), "error");
      return null;
    }
  }

  async function quickAddCardRequest(payload) {
    if (!RUNTIME.writable) {
      showToast(t("toast.readonly_restart"), "warn");
      return null;
    }
    const endpoint = RUNTIME.quick_add_api || "/api/card/quick-add";
    try {
      const { res, data } = await apiPostJson(endpoint, payload);
      if (res.status === 404 && RUNTIME.action_api) {
        return await executeControlAction("quick_capture_card", payload);
      }
      if (!res.ok) {
        showToast(data.message || data.error || t("toast.quick_add_failed"), "error");
        return null;
      }
      return await _applyControlResponse(data, payload && payload.epic_id);
    } catch (err) {
      showToast(t("toast.server_unreachable"), "error");
      return null;
    }
  }

  async function executeControlAction(action, payload) {
    if (!RUNTIME.writable || !RUNTIME.action_api) {
      showToast(t("toast.readonly_restart"), "warn");
      return null;
    }
    try {
      const { res, data } = await apiPostJson(RUNTIME.action_api, { action, payload });
      if (!res.ok) {
        if (res.status === 409 && data.error === "queue_rev_conflict") {
          showToast(data.message || t("toast.queue_conflict"), "warn");
          if (data.snapshot) {
            SNAP = data.snapshot;
            rebuildSnapIndex(SNAP);
            syncQueueRevsFromSnapshot(SNAP);
            updateHeader();
            renderActiveTab();
          } else {
            await refreshSnapshot(true);
          }
        } else if (res.status === 409 && data.error === "card_claimed_by_agent") {
          showToast(data.message || t("toast.card_claimed_locked"), "warn");
        } else {
          showToast(data.message || data.error || t("toast.action_failed"), "error");
        }
        return null;
      }
      return await _applyControlResponse(data, payload && payload.epic_id);
    } catch (err) {
      showToast(t("toast.server_unreachable"), "error");
      return null;
    }
  }

  // --- Theme toggle ---
  function applyTheme(mode, persist, opts) {
    const options = opts && typeof opts === "object" ? opts : {};
    const normMode = mode === "light" || mode === "dark" ? mode : "system";
    const meta = _HAS_DOCUMENT ? document.querySelector('meta[name="color-scheme"]') : null;
    if (normMode === "light" || normMode === "dark") {
      if (meta) meta.content = normMode;
      if (persist) {
        try { localStorage.setItem("eos-color-scheme", normMode); } catch (e) {}
      }
    } else {
      if (meta) meta.content = "light dark";
      if (persist) {
        try { localStorage.removeItem("eos-color-scheme"); } catch (e) {}
      }
    }
    if (persist && options.broadcast !== false) {
      broadcastSyncEvent("theme-change", { theme: normMode });
    }
    if (_HAS_DOCUMENT) {
      document.querySelectorAll("[data-theme]").forEach((btn) => {
        btn.setAttribute("aria-pressed", String(btn.dataset.theme === normMode));
      });
    }
  }

  function initTheme() {
    let saved = "system";
    try {
      const v = localStorage.getItem("eos-color-scheme") || localStorage.getItem("eos-theme");
      if (v === "light" || v === "dark") saved = v;
    } catch (e) {}
    applyTheme(saved, false, { broadcast: false });
    document.querySelectorAll("[data-theme]").forEach((btn) => {
      btn.addEventListener("click", () => applyTheme(btn.dataset.theme, true));
    });
    window.addEventListener("storage", (ev) => {
      if (ev.key === "eos-color-scheme" || ev.key === "eos-theme") {
        applyTheme(ev.newValue === "light" || ev.newValue === "dark" ? ev.newValue : "system", false, { broadcast: false });
      }
    });
  }

  // --- Multi-Monitor Pop-Out & Cross-Window Live Sync ---
  const SYNC_CHANNEL_NAME = "eos-dashboard-sync";
  const SYNC_STORAGE_KEY = "eos-dashboard-sync-event";
  const _SYNC_WINDOW_ID = `win-${Math.random().toString(36).slice(2, 10)}-${Date.now()}`;
  const _STANDARD_POPOUT_TABS = new Set(["overview", "kanban", "epics", "graphs", "audit", "chronology", "finops", "board"]);
  let _syncSeq = 0;
  const _seenSyncIds = new Set();
  let _syncChannel = null;
  let _popoutReconcileTimer = null;
  const _poppedOutWindows = Object.create(null);
  const _poppedOutTabs = new Set();

  function _rememberSeenSyncId(id) {
    if (!id) return false;
    if (_seenSyncIds.has(id)) return false;
    _seenSyncIds.add(id);
    if (_seenSyncIds.size > 64) {
      const first = _seenSyncIds.values().next().value;
      if (first !== undefined) _seenSyncIds.delete(first);
    }
    return true;
  }

  function getPopoutScopeRepoKey() {
    return getActiveRepoId() || "repo";
  }

  function getActivePopoutTabId() {
    if (state.tab === "module" && state.activeModule) {
      return `mod-${state.activeModule}`;
    }
    return state.tab || "overview";
  }

  function resolvePopoutTabId(raw) {
    const s = String(raw == null ? "" : raw).trim();
    if (!s) return null;
    const enabledMods = getEnabledModules();
    if (s === "dag" || s === "knowledge") return "graphs";
    if (s === "reasoning") {
      return (enabledMods.includes("theory") || SNAP.reasoning) ? "mod-theory" : null;
    }
    if (s.startsWith("module:") || s.startsWith("mod-")) {
      const mName = s.startsWith("module:") ? s.slice("module:".length).trim() : s.slice("mod-".length).trim();
      if (!mName || !/^[a-zA-Z0-9_-]+$/.test(mName)) return null;
      if (!enabledMods.includes(mName)) return null;
      return `mod-${mName}`;
    }
    if (_STANDARD_POPOUT_TABS.has(s)) {
      return s;
    }
    return null;
  }

  function getPopoutTabLabel(tabId) {
    const norm = resolvePopoutTabId(tabId) || String(tabId || "overview");
    if (norm.startsWith("mod-")) {
      return formatModuleLabel(norm.slice(4));
    }
    const labelKeys = {
      overview: "tabs.overview",
      kanban: "tabs.kanban",
      epics: "tabs.epics",
      graphs: "tabs.graphs",
      audit: "tabs.audit",
      chronology: "tabs.chronology",
      finops: "tabs.finops",
      board: "tabs.board",
    };
    return t(labelKeys[norm] || "tabs.overview");
  }

  function buildPopoutUrl(tabId, baseHref) {
    const targetTab = resolvePopoutTabId(tabId) || getActivePopoutTabId();
    const fallbackHref = (_HAS_WINDOW && window.location && window.location.href) ? window.location.href : "http://127.0.0.1/";
    let url;
    try {
      url = new URL(baseHref || fallbackHref);
    } catch (_err) {
      url = new URL("http://127.0.0.1/");
    }
    url.searchParams.set("popout", targetTab);
    const repoSlug = getActiveRepoId();
    if (isMultiRepoMode() && repoSlug) {
      url.searchParams.set("repo", repoSlug);
    } else {
      url.searchParams.delete("repo");
    }
    url.hash = `#${targetTab}`;
    return url.toString();
  }

  function _ensureSyncChannel() {
    if (_syncChannel || typeof BroadcastChannel !== "function") return _syncChannel;
    try {
      _syncChannel = new BroadcastChannel(SYNC_CHANNEL_NAME);
      if (!_HAS_WINDOW && typeof _syncChannel.unref === "function") {
        _syncChannel.unref();
      }
      _syncChannel.addEventListener("message", (ev) => {
        if (ev && ev.data) handleSyncMessage(ev.data);
      });
    } catch (_err) {
      _syncChannel = null;
    }
    return _syncChannel;
  }

  function closeSyncChannel() {
    if (_syncChannel) {
      try { _syncChannel.close(); } catch (_err) {}
      _syncChannel = null;
    }
  }

  function broadcastSyncEvent(type, payload) {
    if (!type) return null;
    const msg = {
      id: `${_SYNC_WINDOW_ID}:${++_syncSeq}`,
      sender: _SYNC_WINDOW_ID,
      type: String(type),
      repo: getPopoutScopeRepoKey(),
      payload: payload && typeof payload === "object" ? payload : {},
      ts: Date.now(),
    };
    _rememberSeenSyncId(msg.id);
    const ch = _ensureSyncChannel();
    if (ch) {
      try {
        ch.postMessage(msg);
      } catch (_err) {}
    }
    try {
      if (typeof localStorage !== "undefined" && localStorage) {
        localStorage.setItem(SYNC_STORAGE_KEY, JSON.stringify(msg));
      }
    } catch (_err) {}
    return msg;
  }

  const scheduleCrossWindowRefresh = debounce(() => {
    if (typeof refreshSnapshot === "function") {
      void refreshSnapshot(true);
    }
  }, 120);

  function _reconcilePopoutHandles() {
    let changed = false;
    Object.keys(_poppedOutWindows).forEach((k) => {
      const win = _poppedOutWindows[k];
      let isClosed = false;
      try {
        isClosed = Boolean(!win || win.closed);
      } catch (_err) {
        isClosed = false;
      }
      if (isClosed) {
        delete _poppedOutWindows[k];
        if (_poppedOutTabs.delete(k)) changed = true;
      }
    });
    if (!Object.keys(_poppedOutWindows).length && _popoutReconcileTimer) {
      clearInterval(_popoutReconcileTimer);
      _popoutReconcileTimer = null;
    }
    return changed;
  }

  function _ensurePopoutReconcileTimer() {
    if (_popoutReconcileTimer || !_HAS_WINDOW) return;
    _popoutReconcileTimer = setInterval(() => {
      if (_reconcilePopoutHandles()) {
        syncPopoutIndicators();
      }
    }, 1500);
  }

  function syncPopoutIndicators() {
    _reconcilePopoutHandles();
    if (!_HAS_DOCUMENT) return;
    if (state.isPopout) {
      const hdr = document.getElementById("popoutHeaderBar");
      if (hdr) hdr.hidden = false;
      const repoEl = document.getElementById("popoutRepoName");
      const tabEl = document.getElementById("popoutTabTitle");
      const arWrap = document.getElementById("popoutAutoRefreshWrap");
      const arChk = document.getElementById("popoutAutoRefreshChk");
      const liveBadge = document.getElementById("popoutLiveBadge");
      const activePopId = state.popoutTabId || getActivePopoutTabId();
      if (repoEl) {
        repoEl.textContent = (SNAP && SNAP.meta && (SNAP.meta.repo_name || SNAP.meta.repo_id)) || t("topbar.brand_title");
      }
      if (tabEl) {
        tabEl.textContent = getPopoutTabLabel(activePopId);
      }
      if (arWrap) arWrap.hidden = !LIVE_API;
      if (arChk) arChk.checked = Boolean(state.autoRefresh);
      if (liveBadge) liveBadge.hidden = !LIVE_API;
      const banner = document.getElementById("popoutActiveBanner");
      if (banner) {
        banner.hidden = true;
        banner.innerHTML = "";
      }
      return;
    }

    document.querySelectorAll(".tab-btn").forEach((btn) => {
      const tid = btn.dataset.tab || "";
      btn.classList.toggle("is-popped-out", Boolean(tid && _poppedOutTabs.has(tid)));
    });
    const modBtn = document.getElementById("modulesMenuBtn");
    if (modBtn) {
      const anyModPopped = Array.from(_poppedOutTabs).some((tid) => tid.startsWith("mod-"));
      modBtn.classList.toggle("is-popped-out", anyModPopped);
    }

    const banner = document.getElementById("popoutActiveBanner");
    if (!banner) return;
    const activePopId = getActivePopoutTabId();
    if (!_poppedOutTabs.has(activePopId)) {
      banner.hidden = true;
      banner.innerHTML = "";
      return;
    }
    const tabLabel = getPopoutTabLabel(activePopId);
    banner.hidden = false;
    banner.innerHTML = `
      <div class="popout-banner-msg">
        <span aria-hidden="true">↗</span>
        <span>${esc(t("popout.in_another_window", { tab: tabLabel }))}</span>
      </div>
      <div class="popout-banner-actions">
        <button type="button" id="popoutFocusBtn" class="btn btn-sm" title="${esc(t("popout.focus_window_title"))}">${esc(t("popout.focus_window"))}</button>
        <button type="button" id="popoutBannerDockBtn" class="btn btn-sm btn-primary" title="${esc(t("popout.dock_back_title"))}">
          <span class="popout-arrow-dock" aria-hidden="true">↙</span>
          <span>${esc(t("popout.dock_back"))}</span>
        </button>
      </div>
    `;
    const focusBtn = document.getElementById("popoutFocusBtn");
    if (focusBtn) {
      focusBtn.addEventListener("click", () => focusPoppedOutTab(activePopId));
    }
    const dockBtn = document.getElementById("popoutBannerDockBtn");
    if (dockBtn) {
      dockBtn.addEventListener("click", () => dockBack(activePopId));
    }
  }

  function handleSyncMessage(rawMsg) {
    let msg = rawMsg;
    if (typeof msg === "string") {
      try {
        msg = JSON.parse(msg);
      } catch (_err) {
        return false;
      }
    }
    if (!msg || typeof msg !== "object" || !msg.type) return false;
    if (msg.sender && msg.sender === _SYNC_WINDOW_ID) return false;
    if (msg.id && !_rememberSeenSyncId(msg.id)) return false;

    const payload = msg.payload && typeof msg.payload === "object" ? msg.payload : {};
    const type = String(msg.type);
    if (type === "theme-change") {
      applyTheme(payload.theme, false, { broadcast: false });
      return true;
    }
    if (type === "locale-change") {
      if (payload.locale) {
        void setLocale(payload.locale, { persist: false, broadcast: false, silent: true });
      }
      return true;
    }

    const myRepo = getPopoutScopeRepoKey();
    if (msg.repo && myRepo && msg.repo !== myRepo) {
      return false;
    }

    if (type === "data-mutated") {
      scheduleCrossWindowRefresh();
      return true;
    }
    if (type === "popout-opened") {
      const tid = resolvePopoutTabId(payload.tabId);
      if (!state.isPopout && tid) {
        _poppedOutTabs.add(tid);
        syncPopoutIndicators();
      }
      return true;
    }
    if (type === "popout-closed") {
      const tid = resolvePopoutTabId(payload.tabId);
      if (!state.isPopout && tid) {
        delete _poppedOutWindows[tid];
        _poppedOutTabs.delete(tid);
        syncPopoutIndicators();
      }
      return true;
    }
    if (type === "dock-back") {
      const tid = resolvePopoutTabId(payload.tabId);
      if (state.isPopout) {
        if (tid && tid === state.popoutTabId && payload.source === "main") {
          state._dockBackSent = true;
          if (_HAS_WINDOW && typeof window.close === "function") {
            try { window.close(); } catch (_err) {}
          }
        }
        return true;
      }
      if (tid) {
        delete _poppedOutWindows[tid];
        _poppedOutTabs.delete(tid);
        if (payload.focusTab && _HAS_DOCUMENT && typeof setTab === "function") {
          setTab(tid);
          if (_HAS_WINDOW && typeof window.focus === "function") {
            try { window.focus(); } catch (_err) {}
          }
        }
        syncPopoutIndicators();
      }
      return true;
    }
    if (type === "popout-focus") {
      const tid = resolvePopoutTabId(payload.tabId);
      if (state.isPopout && tid && tid === state.popoutTabId && _HAS_WINDOW && typeof window.focus === "function") {
        try { window.focus(); } catch (_err) {}
      }
      return true;
    }
    return false;
  }

  function popOutTab(tabId) {
    const targetTab = resolvePopoutTabId(tabId) || getActivePopoutTabId();
    const popoutUrl = buildPopoutUrl(targetTab);
    const repoKey = String(getPopoutScopeRepoKey() || "repo").replace(/[^a-zA-Z0-9_-]+/g, "_");
    const winName = `eos-popout-${repoKey}-${targetTab}`;
    let win = null;
    try {
      win = _HAS_WINDOW && typeof window.open === "function"
        ? window.open(popoutUrl, winName, "popup=yes,width=1280,height=840")
        : null;
    } catch (_err) {
      win = null;
    }
    if (!win) {
      showToast(t("toast.popup_blocked"), "warn");
      return null;
    }
    _poppedOutWindows[targetTab] = win;
    _poppedOutTabs.add(targetTab);
    _ensurePopoutReconcileTimer();
    broadcastSyncEvent("popout-opened", { tabId: targetTab });
    syncPopoutIndicators();
    try {
      if (typeof win.focus === "function") win.focus();
    } catch (_err) {}
    return win;
  }

  function focusPoppedOutTab(tabId) {
    const targetTab = resolvePopoutTabId(tabId) || getActivePopoutTabId();
    const win = _poppedOutWindows[targetTab];
    if (win) {
      let isClosed = false;
      try { isClosed = Boolean(win.closed); } catch (_err) { isClosed = false; }
      if (isClosed) {
        delete _poppedOutWindows[targetTab];
        _poppedOutTabs.delete(targetTab);
        syncPopoutIndicators();
        return false;
      }
      try {
        if (typeof win.focus === "function") win.focus();
      } catch (_err) {}
    }
    broadcastSyncEvent("popout-focus", { tabId: targetTab });
    return true;
  }

  function dockBack(tabId) {
    if (state.isPopout) {
      const targetTab = state.popoutTabId || resolvePopoutTabId(tabId) || getActivePopoutTabId();
      state._dockBackSent = true;
      broadcastSyncEvent("dock-back", { tabId: targetTab, focusTab: true, source: "popout" });
      if (_HAS_WINDOW && typeof window.close === "function") {
        try { window.close(); } catch (_err) {}
      }
      return true;
    }
    const targetTab = resolvePopoutTabId(tabId) || getActivePopoutTabId();
    const win = _poppedOutWindows[targetTab];
    delete _poppedOutWindows[targetTab];
    _poppedOutTabs.delete(targetTab);
    broadcastSyncEvent("dock-back", { tabId: targetTab, focusTab: false, source: "main" });
    if (win) {
      try {
        if (!win.closed && typeof win.close === "function") win.close();
      } catch (_err) {}
    }
    syncPopoutIndicators();
    return true;
  }

  function isTabPoppedOut(tabId) {
    const norm = resolvePopoutTabId(tabId);
    return Boolean(norm && _poppedOutTabs.has(norm));
  }

  function getPoppedOutTabs() {
    _reconcilePopoutHandles();
    return Array.from(_poppedOutTabs);
  }

  const __EOS_POPOUT_API__ = {
    SYNC_CHANNEL_NAME,
    SYNC_STORAGE_KEY,
    buildPopoutUrl,
    resolvePopoutTabId,
    getActivePopoutTabId,
    getPopoutTabLabel,
    popOutTab,
    dockBack,
    focusPoppedOutTab,
    isTabPoppedOut,
    getPoppedOutTabs,
    broadcastSyncEvent,
    handleSyncMessage,
    closeSyncChannel,
    syncPopoutIndicators,
    getPoppedOutWindows: () => _poppedOutWindows,
  };
  if (_HAS_WINDOW) {
    window.__EOS_POPOUT_API__ = __EOS_POPOUT_API__;
  }

  // --- Native Dialog Inspector with Safari fallback ---
  const inspectorDialog = _HAS_DOCUMENT ? document.getElementById("inspectorDialog") : null;
  const inspectorTitle = _HAS_DOCUMENT ? document.getElementById("inspectorTitle") : null;
  const inspectorBadges = _HAS_DOCUMENT ? document.getElementById("inspectorBadges") : null;
  const inspectorBody = _HAS_DOCUMENT ? document.getElementById("inspectorBody") : null;

  function bugBadgesHtml(it) {
    if (!it || !it.is_bug) return "";
    const sev = it.severity ? `<span class="pill pill-sev-${esc(it.severity)}">${esc(it.severity)}</span>` : "";
    return `<span class="pill pill-bug">BUG</span>${sev}`;
  }

  function severityRank(it) {
    if (!it || !it.is_bug) return 9;
    const s = String(it.severity || "").toUpperCase();
    return s === "P0" ? 0 : s === "P1" ? 1 : s === "P2" ? 2 : s === "P3" ? 3 : 4;
  }

  function initDialogFallback() {
    if (!("closedBy" in HTMLDialogElement.prototype)) {
      const outside = (e, dlg) => {
        const r = dlg.getBoundingClientRect();
        return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
      };
      for (const dlg of document.querySelectorAll('dialog[closedby="any"]')) {
        let pressedOutside = false;
        dlg.addEventListener("pointerdown", (e) => {
          pressedOutside = outside(e, dlg);
        });
        dlg.addEventListener("pointerup", (e) => {
          if (pressedOutside && outside(e, dlg)) dlg.close();
        });
      }
    }
    inspectorDialog.addEventListener("close", () => {
      inspectorDialog.returnValue = "";
      state.activeInspectorUid = null;
      state.activeInspectorForm = null;
    });
    const cmdDlg = document.getElementById("cmdPalette");
    if (cmdDlg) {
      cmdDlg.addEventListener("close", () => {
        cmdDlg.returnValue = "";
      });
    }
  }

  function openInspector({ title, badgesHtml, bodyHtml }) {
    inspectorTitle.textContent = title || t("inspector.details");
    inspectorBadges.innerHTML = badgesHtml || "";
    inspectorBody.innerHTML = bodyHtml || "";
    if (!inspectorDialog.open) {
      inspectorDialog.showModal();
    }
    inspectorBody.scrollTop = 0;
  }

  function extractScopeFromMarkdown(md) {
    const raw = String(md || "");
    if (!raw) return "";
    const m = raw.match(/(?:^|\n)##\s+Scope\s*\n([\s\S]*?)(?=\n##\s+|\s*$)/i);
    if (m) return m[1].trim();
    return "";
  }

  function evaluateCardClaimLiveness(it) {
    if (!it || !it.claimed) return { stalled: false, longLock: false, reason: "", hbAgeMin: null, claimAgeMin: null };
    const b = (SNAP && SNAP.board) || {};
    const presList = Array.isArray(b.presence) ? b.presence : [];
    const reclaimCfg = b.reclaim_config || {};
    const idleMin = Number(reclaimCfg.idle_timeout_minutes) || 60;
    const localStallMin = Number(reclaimCfg.local_stall_minutes) || 20;
    const maxBlockMin = reclaimCfg.max_blocking_claim_minutes != null ? Number(reclaimCfg.max_blocking_claim_minutes) : null;
    const pres = presList.find((p) =>
      (p.card && p.card === it.id && (!p.epic || p.epic === it.epic_id)) ||
      (p.agent && it.claimed_by && p.agent === it.claimed_by && (!p.card || p.card === it.id))
    ) || null;
    const hbAgeMin = pres && typeof pres.age_seconds === "number" ? pres.age_seconds / 60 : null;
    let claimAgeMin = null;
    if (it.updated_at) {
      const parsed = Date.parse(String(it.updated_at).replace(" ET", ""));
      if (!Number.isNaN(parsed)) {
        claimAgeMin = Math.max(0, (Date.now() - parsed) / 60000);
      }
    }
    const longLock = Boolean(maxBlockMin && maxBlockMin > 0 && claimAgeMin !== null && claimAgeMin >= maxBlockMin);
    const stalledByHb = hbAgeMin !== null && hbAgeMin >= localStallMin;
    const stalledNoHb = !pres && claimAgeMin !== null && claimAgeMin >= idleMin;
    const stalled = Boolean(longLock || stalledByHb || stalledNoHb);
    let reason = "";
    if (longLock) reason = t("inspector.liveness_long_lock", { minutes: Math.round(claimAgeMin), max: maxBlockMin });
    else if (stalledByHb) reason = t("inspector.liveness_stalled_hb", { minutes: Math.round(hbAgeMin), max: localStallMin });
    else if (stalledNoHb) reason = t("inspector.liveness_offline_idle", { minutes: Math.round(claimAgeMin), max: idleMin });
    return { stalled, longLock, reason, hbAgeMin, claimAgeMin, pres };
  }

  function renderInspectorForm(it) {
    if (!state.activeInspectorForm) return "";
    if (state.activeInspectorForm === "edit" && !it.claimed) {
      const scopeSeed = extractScopeFromMarkdown(it.markdown) || it.excerpt || "";
      const stages = ["S0", "S1", "S2", "S3", "S4", "S5", "S6", "S7", "BUG", "IDE", "NOT", "CRM", "WCH", "PAP"];
      const curStage = String(it.stage || "S1").toUpperCase();
      if (!stages.includes(curStage)) stages.push(curStage);
      return `<form class="inline-form" id="inspActionForm" data-form-action="card_edit">
        <strong>✏️ ${esc(t("inspector.edit_card_heading"))} <code>${esc(it.id)}</code></strong>
        <label style="font-size:12px;font-weight:600">${esc(t("inspector.field_title"))}
          <input name="title" type="text" required value="${esc(it.title || "")}">
        </label>
        <label style="font-size:12px;font-weight:600">${esc(t("inspector.field_scope"))}
          <textarea name="scope" id="editCardScopeInput" rows="4" required placeholder="${esc(t("inspector.field_scope_placeholder"))}">${esc(scopeSeed)}</textarea>
        </label>
        <div class="board-compose-row">
          <label style="font-size:12px;font-weight:600">${esc(t("inspector.field_priority"))}
            <input name="priority" type="number" step="1" value="${it.priority != null ? esc(it.priority) : ""}" placeholder="${esc(t("inspector.field_priority_placeholder"))}">
          </label>
          <label style="font-size:12px;font-weight:600">${esc(t("inspector.field_stage"))}
            <select name="stage">
              ${stages.map((st) => `<option value="${esc(st)}" ${curStage === st ? "selected" : ""}>${esc(st)}</option>`).join("")}
            </select>
          </label>
          <label style="font-size:12px;font-weight:600">${esc(t("inspector.field_tags"))}
            <input name="tags" type="text" value="${esc((it.tags || []).join(", "))}" placeholder="frontend, bug">
          </label>
        </div>
        <div class="board-compose-row" style="grid-template-columns:repeat(2,minmax(0,1fr))">
          <label style="font-size:12px;font-weight:600">${esc(t("inspector.field_depends_on"))}
            <input name="depends_on" type="text" value="${esc((it.depends_on_raw || it.depends_on || []).join(", "))}" placeholder="S1-01, S1-02">
          </label>
          <label style="font-size:12px;font-weight:600">${esc(t("inspector.field_owns_paths"))}
            <input name="owns_paths" type="text" value="${esc((it.owns_paths || []).join(", "))}" placeholder="framework/site_assets/app.js">
          </label>
        </div>
        <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap">
          <label class="checkbox-label" style="font-weight:600">
            <input name="hold" type="checkbox" ${it.hold ? "checked" : ""}> ${esc(t("inspector.hold_card"))}
          </label>
          <input name="hold_reason" type="text" value="${esc(it.hold_reason || "")}" placeholder="${esc(t("inspector.hold_reason_placeholder"))}" style="flex:1;min-width:180px">
        </div>
        <div style="display:flex;gap:8px">
          <button type="submit" class="btn btn-primary btn-sm">${esc(t("inspector.save_card_changes"))}</button>
          <button type="button" class="btn btn-sm" data-cancel-form>${esc(t("common.cancel"))}</button>
        </div>
      </form>`;
    }
    if (state.activeInspectorForm === "message_agent" && it.claimed) {
      const targetAgent = `@${it.claimed_by || "agent"}`;
      return `<form class="inline-form" id="inspActionForm" data-form-action="message_agent">
        <strong>💬 ${esc(t("inspector.message_agent_title", { agent: targetAgent, card: it.id }))}</strong>
        <div style="font-size:12px;color:var(--text-secondary)">${esc(t("inspector.message_agent_desc", { agent: targetAgent, ref: `${it.epic_id}/${it.id}` }))}</div>
        <label style="font-size:12px;font-weight:600">${esc(t("common.to"))}
          <input name="to" type="text" value="${esc(targetAgent)}" required>
        </label>
        <label style="font-size:12px;font-weight:600">${esc(t("common.message"))}
          <textarea name="message" required rows="3" placeholder="${esc(t("inspector.message_agent_placeholder", { agent: targetAgent }))}"></textarea>
        </label>
        <div style="display:flex;gap:8px">
          <button type="submit" class="btn btn-primary btn-sm">${esc(t("inspector.send_high_priority"))}</button>
          <button type="button" class="btn btn-sm" data-cancel-form>${esc(t("common.cancel"))}</button>
        </div>
      </form>`;
    }
    if (state.activeInspectorForm === "discuss_board") {
      return `<form class="inline-form" id="inspActionForm" data-form-action="discuss_board">
        <strong>💬 ${esc(t("inspector.discuss_board_title", { card: it.id }))}</strong>
        <div class="board-compose-row" style="grid-template-columns:repeat(2,minmax(0,1fr))">
          <label style="font-size:12px;font-weight:600">${esc(t("common.to"))}
            <input name="to" type="text" value="${esc(it.claimed && it.claimed_by ? `@${it.claimed_by}` : "@all")}" required>
          </label>
          <label style="font-size:12px;font-weight:600">${esc(t("common.kind"))}
            <select name="kind">
              <option value="note" selected>note</option>
              <option value="question">question</option>
              <option value="handoff">handoff</option>
              <option value="request">request</option>
              <option value="directive">directive</option>
            </select>
          </label>
        </div>
        <label style="font-size:12px;font-weight:600">${esc(t("common.message"))}
          <textarea name="message" required rows="3" placeholder="${esc(t("inspector.discuss_board_placeholder", { ref: `${it.epic_id}/${it.id}` }))}"></textarea>
        </label>
        <div style="display:flex;gap:8px">
          <button type="submit" class="btn btn-primary btn-sm">${esc(t("inspector.post_to_board"))}</button>
          <button type="button" class="btn btn-sm" data-cancel-form>${esc(t("common.cancel"))}</button>
        </div>
      </form>`;
    }
    if (state.activeInspectorForm === "comment") {
      return `<form class="inline-form" id="inspActionForm" data-form-action="card_comment">
        <strong>📝 ${esc(t("inspector.add_comment_title", { card: it.id }))}</strong>
        <textarea name="message" required rows="3" placeholder="${esc(t("inspector.add_comment_placeholder"))}"></textarea>
        <div style="display:flex;gap:8px">
          <button type="submit" class="btn btn-primary btn-sm">${esc(t("inspector.post_comment"))}</button>
          <button type="button" class="btn btn-sm" data-cancel-form>${esc(t("common.cancel"))}</button>
        </div>
      </form>`;
    }
    if (state.activeInspectorForm === "follow_on") {
      return `<form class="inline-form" id="inspActionForm" data-form-action="add_follow_on">
        <strong>${esc(t("inspector.follow_on_title", { card: it.id }))}</strong>
        <input name="title" type="text" required placeholder="${esc(t("inspector.follow_on_title_placeholder"))}">
        <textarea name="scope" placeholder="${esc(t("inspector.follow_on_scope_placeholder"))}"></textarea>
        <div style="display:flex;gap:8px">
          <button type="submit" class="btn btn-primary btn-sm">${esc(t("inspector.create_follow_on"))}</button>
          <button type="button" class="btn btn-sm" data-cancel-form>${esc(t("common.cancel"))}</button>
        </div>
      </form>`;
    }
    if (state.activeInspectorForm === "inbox") {
      return `<form class="inline-form" id="inspActionForm" data-form-action="queue_inbox">
        <strong>${esc(t("inspector.queue_inbox_title", { epic: it.epic_id }))}</strong>
        <textarea name="message" required placeholder="${esc(t("inspector.queue_inbox_placeholder"))}"></textarea>
        <div style="display:flex;gap:8px">
          <button type="submit" class="btn btn-primary btn-sm">${esc(t("inspector.queue_directive"))}</button>
          <button type="button" class="btn btn-sm" data-cancel-form>${esc(t("common.cancel"))}</button>
        </div>
      </form>`;
    }
    if (state.activeInspectorForm === "hold") {
      return `<form class="inline-form" id="inspActionForm" data-form-action="set_hold">
        <strong>${esc(t("inspector.place_hold_title", { card: it.id }))}</strong>
        <input name="reason" type="text" placeholder="${esc(t("inspector.place_hold_placeholder"))}">
        <div style="display:flex;gap:8px">
          <button type="submit" class="btn btn-primary btn-sm">${esc(t("inspector.confirm_hold"))}</button>
          <button type="button" class="btn btn-sm" data-cancel-form>${esc(t("common.cancel"))}</button>
        </div>
      </form>`;
    }
    if (state.activeInspectorForm === "answer") {
      return `<form class="inline-form" id="inspActionForm" data-form-action="answer_awaiting">
        <strong>${esc(t("inspector.answer_title", { card: it.id }))}</strong>
        ${it.question ? `<div style="font-size:12px;color:var(--text-secondary)">${esc(t("inspector.answer_question_prefix"))} ${esc(it.question)}</div>` : ""}
        <textarea name="answer" required placeholder="${esc(t("inspector.answer_placeholder"))}"></textarea>
        <div style="display:flex;gap:8px">
          <button type="submit" class="btn btn-primary btn-sm">${esc(t("inspector.record_answer"))}</button>
          <button type="button" class="btn btn-sm" data-cancel-form>${esc(t("common.cancel"))}</button>
        </div>
      </form>`;
    }
    if (state.activeInspectorForm === "move_to_private" && !it.claimed && !it.private) {
      return `<form class="inline-form" id="inspActionForm" data-form-action="move_to_private">
        <strong>🔒 ${esc(t("privacy.move_modal_title", { card: it.id }))}</strong>
        <div class="move-private-warning">${esc(t("privacy.move_warning"))}</div>
        <div id="movePrivateStreamsStatus" style="font-size:12px;color:var(--text-secondary)">${esc(t("privacy.move_loading_streams"))}</div>
        <label style="font-size:12px;font-weight:600">${esc(t("privacy.move_dest_label"))}
          <select name="target_stream_id" id="movePrivateStreamSel" required disabled></select>
        </label>
        <label class="move-private-confirm-row">
          <input type="checkbox" name="confirm" id="movePrivateConfirmChk" required>
          <span>${esc(t("privacy.move_confirm_checkbox"))}</span>
        </label>
        <div style="display:flex;gap:8px">
          <button type="submit" id="movePrivateSubmitBtn" class="btn btn-primary btn-sm" disabled>${esc(t("privacy.move_submit_btn"))}</button>
          <button type="button" class="btn btn-sm" data-cancel-form>${esc(t("common.cancel"))}</button>
        </div>
      </form>`;
    }
    return "";
  }

  function renderPrivacyBadgeHtml(isPrivate, opts) {
    const options = opts && typeof opts === "object" ? opts : {};
    if (isPrivate) {
      const label = options.short ? t("privacy.badge_private_short") : t("privacy.badge_private");
      return `<span class="pill pill-private" title="${esc(t("privacy.badge_private_title"))}">🔒 ${esc(label)}</span>`;
    }
    return `<span class="pill pill-tracked" title="${esc(t("privacy.badge_tracked_title"))}">${esc(t("privacy.badge_tracked"))}</span>`;
  }

  function shouldShowDirtyDiffPanel(it, liveness) {
    if (!it || it.item_kind !== "card") return false;
    if (it.status === "blocked" || it.effective_status === "blocked") return true;
    if (it.claimed || it.status === "in_progress" || it.effective_status === "claimed") return true;
    if (it.worktree) return true;
    if (liveness && liveness.pres && liveness.pres.worktree) return true;
    const presList = (SNAP && SNAP.board && Array.isArray(SNAP.board.presence)) ? SNAP.board.presence : [];
    if (presList.some((p) => p && p.card === it.id && (!p.epic || p.epic === it.epic_id) && p.worktree)) return true;
    if (typeof it.markdown === "string") {
      if (/^worktree:\s*\S+/m.test(it.markdown)) return true;
      if (/reclaimed stalled dirty card|claim_epoch/i.test(it.markdown) && it.status !== "done") return true;
    }
    return false;
  }

  function _makeDirtyDiffEl(tag, className, text) {
    const el = document.createElement(tag);
    if (className) el.className = className;
    if (text !== undefined && text !== null) el.textContent = String(text);
    return el;
  }

  function renderDirtyDiffDom(hostEl, data, it, opts) {
    if (!hostEl || !_HAS_DOCUMENT) return;
    const options = opts && typeof opts === "object" ? opts : {};
    while (hostEl.firstChild) hostEl.removeChild(hostEl.firstChild);

    if (!data || typeof data !== "object") {
      hostEl.appendChild(_makeDirtyDiffEl("div", "dirty-diff-banner is-warn", t("inspector.dirty_diff_load_failed")));
      return;
    }

    // Meta bar: source badge, worktree, branch, claim_epoch, refresh button
    const metaBar = _makeDirtyDiffEl("div", "dirty-diff-meta-bar");
    const chips = _makeDirtyDiffEl("div", "dirty-diff-meta-chips");
    if (data.source === "live") {
      chips.appendChild(_makeDirtyDiffEl("span", "pill pill-live", t("inspector.dirty_diff_source_live")));
    } else if (data.source === "reclaim_snapshot") {
      chips.appendChild(_makeDirtyDiffEl("span", "pill pill-deferred", t("inspector.dirty_diff_source_snapshot")));
    }
    if (data.worktree) {
      const wtPill = _makeDirtyDiffEl("span", "pill pill-mono dirty-diff-wt-pill");
      wtPill.setAttribute("dir", "ltr");
      wtPill.title = String(data.worktree);
      wtPill.textContent = `${t("inspector.dirty_diff_worktree_label")}: ${String(data.worktree)}`;
      chips.appendChild(wtPill);
    }
    if (data.branch) {
      const brPill = _makeDirtyDiffEl("span", "pill pill-mono");
      brPill.setAttribute("dir", "ltr");
      brPill.textContent = `${t("inspector.dirty_diff_branch_label")}: ${String(data.branch)}`;
      chips.appendChild(brPill);
    }
    if (data.claim_epoch != null) {
      chips.appendChild(
        _makeDirtyDiffEl("span", "pill pill-mono", t("inspector.dirty_diff_epoch_label", { epoch: Number(data.claim_epoch || 0) }))
      );
    }
    metaBar.appendChild(chips);
    if (typeof options.onRefresh === "function") {
      const refBtn = _makeDirtyDiffEl("button", "btn btn-sm", t("common.refresh"));
      refBtn.type = "button";
      refBtn.addEventListener("click", () => options.onRefresh());
      metaBar.appendChild(refBtn);
    }
    hostEl.appendChild(metaBar);

    if (!data.ok) {
      let msg = t("inspector.dirty_diff_load_failed");
      let cls = "dirty-diff-banner is-warn";
      if (data.decision === "unavailable_remote") {
        msg = t("inspector.dirty_diff_unavailable_remote");
      } else if (data.decision === "unavailable_missing") {
        msg = t("inspector.dirty_diff_unavailable_missing");
      } else if (data.decision === "deny_outside_worktree_boundary") {
        msg = t("inspector.dirty_diff_outside_boundary");
        cls = "dirty-diff-banner is-danger";
      } else if (data.decision === "deny_public_export") {
        msg = t("inspector.dirty_diff_public_denied");
        cls = "dirty-diff-banner is-danger";
      }
      hostEl.appendChild(_makeDirtyDiffEl("div", cls, msg));
    } else if (Number(data.total_files || 0) === 0) {
      hostEl.appendChild(_makeDirtyDiffEl("div", "dirty-diff-banner is-ok", t("inspector.dirty_diff_clean")));
    } else {
      const redCount = Number(data.redaction_count || 0);
      if (redCount > 0) {
        hostEl.appendChild(
          _makeDirtyDiffEl("div", "dirty-diff-banner is-shield", `🛡 ${t("inspector.dirty_diff_redacted_notice", { count: redCount })}`)
        );
      }
      if (data.truncated) {
        hostEl.appendChild(
          _makeDirtyDiffEl(
            "div",
            "dirty-diff-banner is-warn",
            t("inspector.dirty_diff_truncated_notice", {
              shown_files: Number(data.shown_files || 0),
              total_files: Number(data.total_files || 0),
              omitted_files: Number(data.omitted_files || 0),
              shown_lines: Number(data.shown_lines || 0),
              total_lines: Number(data.total_lines || 0),
              omitted_lines: Number(data.omitted_lines || 0),
            })
          )
        );
      }

      const filesList = Array.isArray(data.files) ? data.files : [];
      if (filesList.length) {
        const filesBox = _makeDirtyDiffEl("div", "dirty-diff-files");
        filesBox.appendChild(
          _makeDirtyDiffEl(
            "strong",
            "",
            t("inspector.dirty_diff_files_heading", {
              shown: Number(data.shown_files || filesList.length),
              total: Number(data.total_files || filesList.length),
            })
          )
        );
        filesList.forEach((f) => {
          const row = _makeDirtyDiffEl("div", "dirty-diff-file-row");
          const left = _makeDirtyDiffEl("div", "dirty-diff-file-left");
          left.appendChild(_makeDirtyDiffEl("span", "pill pill-mono", String(f.status || "M")));
          const pathCode = _makeDirtyDiffEl("code", "dirty-diff-file-path", String(f.path || ""));
          pathCode.setAttribute("dir", "ltr");
          left.appendChild(pathCode);
          row.appendChild(left);

          const stats = _makeDirtyDiffEl("div", "dirty-diff-file-stats");
          stats.appendChild(_makeDirtyDiffEl("span", "pill dirty-diff-stat-add", `+${Number(f.added || 0)}`));
          stats.appendChild(_makeDirtyDiffEl("span", "pill dirty-diff-stat-del", `-${Number(f.removed || 0)}`));
          if (f.sensitive) {
            stats.appendChild(_makeDirtyDiffEl("span", "pill pill-private", `🛡 ${t("inspector.dirty_diff_sensitive_badge")}`));
          } else if (f.binary) {
            stats.appendChild(_makeDirtyDiffEl("span", "pill pill-moved", t("inspector.dirty_diff_binary_badge")));
          }
          row.appendChild(stats);
          filesBox.appendChild(row);
        });
        hostEl.appendChild(filesBox);
      }

      const rawText = String(data.diff_text || "");
      const diffLines = rawText
        ? rawText.split("\n")
        : filesList.flatMap((f) => Array.isArray(f.diff_lines) ? f.diff_lines : []);
      if (diffLines.length) {
        const codeEl = _makeDirtyDiffEl("div", "dirty-diff-code");
        codeEl.setAttribute("dir", "ltr");
        diffLines.forEach((line) => {
          const lnStr = String(line);
          let lineCls = "dirty-diff-line";
          if (lnStr.includes("[SENSITIVE FILE") || lnStr.includes("[REDACTED_SECRET]")) {
            lineCls += " is-redacted";
          } else if (lnStr.startsWith("diff --git") || lnStr.startsWith("+++") || lnStr.startsWith("---")) {
            lineCls += " is-file";
          } else if (lnStr.startsWith("@@")) {
            lineCls += " is-hunk";
          } else if (lnStr.startsWith("+")) {
            lineCls += " is-add";
          } else if (lnStr.startsWith("-")) {
            lineCls += " is-del";
          }
          codeEl.appendChild(_makeDirtyDiffEl("div", lineCls, lnStr));
        });
        hostEl.appendChild(codeEl);
      }
    }

    const hints = Array.isArray(data.hint_commands) ? data.hint_commands : [];
    if (hints.length) {
      const hintsWrap = _makeDirtyDiffEl("div", "dirty-diff-hints");
      hintsWrap.appendChild(_makeDirtyDiffEl("strong", "", t("inspector.dirty_diff_hints_heading")));
      hints.forEach((cmd) => {
        const cmdRow = _makeDirtyDiffEl("div", "dirty-diff-cmd-row");
        const cmdCode = _makeDirtyDiffEl("code", "dirty-diff-cmd-code", String(cmd));
        cmdCode.setAttribute("dir", "ltr");
        const copyBtn = _makeDirtyDiffEl("button", "btn btn-sm", t("inspector.dirty_diff_copy_cmd"));
        copyBtn.type = "button";
        copyBtn.dataset.copyText = String(cmd);
        cmdRow.appendChild(cmdCode);
        cmdRow.appendChild(copyBtn);
        hintsWrap.appendChild(cmdRow);
      });
      hostEl.appendChild(hintsWrap);
    }

    if (it && it.status === "blocked" && RUNTIME.writable && RUNTIME.action_api && !it.claimed) {
      const unblockBar = _makeDirtyDiffEl("div", "dirty-diff-unblock-bar");
      unblockBar.appendChild(_makeDirtyDiffEl("div", "", t("inspector.unblock_hint")));
      const actionsRow = _makeDirtyDiffEl("div", "dirty-diff-unblock-actions");
      const unblockBtn = _makeDirtyDiffEl("button", "btn btn-sm btn-primary", t("inspector.btn_unblock_todo"));
      unblockBtn.type = "button";
      unblockBtn.id = "dirtyDiffUnblockBtn";
      const confirmBox = _makeDirtyDiffEl("div", "dirty-diff-unblock-actions");
      confirmBox.hidden = true;
      const confirmMsg = _makeDirtyDiffEl("span", "", t("inspector.unblock_confirm_prompt", { card: it.id }));
      const confirmBtn = _makeDirtyDiffEl("button", "btn btn-sm btn-danger", t("inspector.unblock_confirm_btn"));
      confirmBtn.type = "button";
      confirmBtn.id = "dirtyDiffUnblockConfirmBtn";
      const cancelBtn = _makeDirtyDiffEl("button", "btn btn-sm", t("common.cancel"));
      cancelBtn.type = "button";

      unblockBtn.addEventListener("click", () => {
        unblockBtn.hidden = true;
        confirmBox.hidden = false;
      });
      cancelBtn.addEventListener("click", () => {
        confirmBox.hidden = true;
        unblockBtn.hidden = false;
      });
      confirmBtn.addEventListener("click", async () => {
        confirmBtn.disabled = true;
        const ok = await executeControlAction("unblock_to_todo", {
          epic_id: it.epic_id,
          card_id: it.id,
          confirm: true,
          by: getLocalHandle(),
        });
        if (ok) {
          if (!(ok && (ok.message || (ok.result && ok.result.message)))) {
            showToast(t("inspector.unblock_success", { card: it.id }), "ok");
          }
          openItemInspector(it.uid);
        } else {
          confirmBtn.disabled = false;
        }
      });

      confirmBox.appendChild(confirmMsg);
      confirmBox.appendChild(confirmBtn);
      confirmBox.appendChild(cancelBtn);
      actionsRow.appendChild(unblockBtn);
      actionsRow.appendChild(confirmBox);
      unblockBar.appendChild(actionsRow);
      hostEl.appendChild(unblockBar);
    }
  }

  function openItemInspector(uid) {
    const it = itemByUid(uid);
    if (!it) return;
    state.activeInspectorUid = uid;

    const badges = [
      `<span class="pill pill-mono">${esc(it.id)}</span>`,
      it.claimed
        ? `<span class="pill pill-claimed"><span class="pulse-dot"></span> ${esc(t("status.claimed"))} · ${esc(it.claimed_by)}</span>`
        : `<span class="pill ${pillClass(it.effective_status)}">${esc(statusLabel(it.effective_status))}</span>`,
      `<span class="pill">${esc(it.stream_title)}</span>`,
    ];
    if (it.priority != null) badges.push(`<span class="pill pill-prio">P${esc(it.priority)}</span>`);
    if (it.is_bug) badges.push(bugBadgesHtml(it));
    if (it.hold) badges.push(`<span class="pill pill-held">${esc(t("card.paused_on_hold"))}</span>`);
    if (it.epic_id) badges.push(`<span class="pill pill-mono">${esc(it.epic_id)}</span>`);
    if (it.item_kind === "card") badges.push(renderPrivacyBadgeHtml(Boolean(it.private), { short: false }));
    else if (it.private) badges.push(renderPrivacyBadgeHtml(true, { short: false }));
    if (it.stale_evidence) badges.push(`<span class="pill pill-danger">${esc(t("inspector.stale_evidence"))}</span>`);
    const cardProofRow = it.item_kind === "card" ? findCardProofReadiness(SNAP, it) : null;
    if (cardProofRow) {
      const prCls = classifyCardProofReadiness(cardProofRow, getProofReadinessData(SNAP).config);
      badges.push(`<span class="pill ${esc(prCls.pillClass)}">${esc(t("proof.readiness_pill", { status: prCls.label }))}</span>`);
    }

    function renderPathChip(rawPath) {
      const full = String(rawPath || "").trim();
      const parts = full.split("/");
      const base = parts.pop() || full;
      const dir = parts.length ? (parts.length > 2 ? `…/${parts.slice(-2).join("/")}/` : `${parts.join("/")}/`) : "";
      return `<button type="button" class="path-chip" data-copy-path="${esc(full)}" title="${esc(t("inspector.copy_path_title", { path: full }))}">` +
        (dir ? `<span class="path-chip-dir">${esc(dir)}</span>` : "") +
        `<span class="path-chip-name">${esc(base)}</span>` +
        `</button>`;
    }

    const metaCells = [];
    const addCell = (label, val, fullWidth) => {
      if (val) {
        const cls = fullWidth ? "meta-cell meta-cell-full" : "meta-cell";
        metaCells.push(`<div class="${cls}"><div class="meta-cell-label">${esc(label)}</div><div class="meta-cell-val">${val}</div></div>`);
      }
    };
    addCell(t("inspector.meta_file"), renderPathChip(it.rel_path), true);
    if (it.stage) addCell(t("inspector.meta_stage"), esc(it.stage));
    if (it.owner) addCell(t("inspector.meta_owner"), esc(it.owner));
    if (it.claimed) addCell(t("inspector.meta_active_lock"), esc(t("inspector.claimed_lock_desc", { agent: it.claimed_by })));
    if (it.session_tool || it.session_id) {
      const sLbl = [it.session_tool, it.chat_title, it.session_id ? `<code>${esc(it.session_id)}</code>` : ""].filter(Boolean).join(" · ");
      addCell(t("inspector.meta_agent_session"), sLbl);
    }
    if (it.priority != null) addCell(t("inspector.meta_priority"), `P${esc(it.priority)}`);
    if (it.hold) addCell(t("inspector.meta_owner_hold"), esc(it.hold_reason || t("inspector.paused_by_owner")));
    const wakeInfo = getCardWakeTriggerInfo(it);
    if (wakeInfo) {
      const wakeDescParts = [];
      if (wakeInfo.decision === "surface_ready_to_wake") wakeDescParts.push(t("wake.ready_badge"));
      else if (wakeInfo.is_snoozed && wakeInfo.snoozed_until) wakeDescParts.push(t("wake.snoozed_badge", { date: wakeInfo.snoozed_until }));
      else wakeDescParts.push(t("wake.waiting_badge"));
      if (wakeInfo.summary) wakeDescParts.push(wakeInfo.summary);
      addCell(t("wake.inspector_label"), esc(wakeDescParts.join(" · ")), true);
    }
    if (it.awaiting) addCell(t("inspector.meta_awaiting"), `${esc(it.awaiting)}${it.question ? " — " + esc(it.question) : ""}`);
    const cardTel = it.telemetry || (SNAP.telemetry && SNAP.telemetry.by_card && SNAP.telemetry.by_card[it.uid]) || null;
    const cardTelText = formatTelemetrySummary(cardTel);
    if (cardTelText) addCell(t("inspector.meta_telemetry"), esc(cardTelText));
    const cardBud = it.budget_status && it.budget_status.has_budget ? it.budget_status : null;
    if (cardBud) {
      const bStatus = String(cardBud.status || "ok");
      const bPct = Math.min(100, Math.round(Number((cardBud.ratios && cardBud.ratios.max) || 0) * 100));
      const bCls = bStatus === "exceeded" ? "is-exceeded" : bStatus === "warning" ? "is-warn" : "is-ok";
      const bLbl = bStatus === "exceeded" ? t("inspector.budget_exceeded") : bStatus === "warning" ? t("inspector.budget_warning") : t("inspector.budget_within");
      const lim = cardBud.limits || {};
      const usg = cardBud.usage || {};
      const parts = [];
      if (lim.max_tokens != null) parts.push(`${formatLocalizedNumber(usg.tokens || 0)} / ${formatLocalizedNumber(lim.max_tokens)} tok`);
      if (lim.max_cost_usd != null) parts.push(`$${Number(usg.cost_usd || 0).toFixed(2)} / $${Number(lim.max_cost_usd).toFixed(2)}`);
      if (lim.max_wall_minutes != null) parts.push(`${Number(usg.wall_minutes || 0).toFixed(1)}m / ${Number(lim.max_wall_minutes)}m`);
      const budHtml = `
        <div class="card-budget-wrap">
          <div class="card-budget-row">
            <span class="pill card-budget-pill ${bCls}">${esc(bLbl)} · ${bPct}%</span>
            <span class="pill pill-mono">${esc(cardBud.effective_on_exceed || lim.on_exceed || "pause_and_escalate")}</span>
          </div>
          <div class="card-budget-bar" role="progressbar" aria-valuenow="${bPct}" aria-valuemin="0" aria-valuemax="100">
            <div class="card-budget-fill ${bCls}" style="width:${bPct}%"></div>
          </div>
          <div class="card-budget-meta">${esc(parts.join(" · "))}</div>
        </div>
      `;
      addCell(t("inspector.meta_card_budget"), budHtml, true);
    }
    if (it.org) addCell(t("inspector.meta_org"), esc(it.org));
    if (it.contact) addCell(t("inspector.meta_contact"), esc(it.contact));
    if (it.entity_type) addCell(t("inspector.meta_entity_type"), esc(it.entity_type));
    if (it.pipeline_stage) addCell(t("inspector.meta_pipeline_stage"), esc(it.pipeline_stage));
    if (it.last_touch) addCell(t("inspector.meta_last_touch"), esc(it.last_touch));
    if (it.next_due) addCell(t("inspector.meta_next_due"), esc(it.next_due));
    if (it.moved_to) {
      addCell(
        t("inspector.meta_moved_to"),
        `<button type="button" class="btn btn-sm" data-open-item="${esc(it.moved_to)}">${esc(it.moved_to)}</button>`
      );
    }
    if (it.tags && it.tags.length) {
      addCell(
        t("inspector.meta_tags"),
        `<div class="meta-chip-list">${it.tags.map((tag) => `<span class="pill">${esc(tag)}</span>`).join("")}</div>`,
        it.tags.length > 4
      );
    }
    if (it.depends_on && it.depends_on.length) {
      addCell(
        t("inspector.meta_depends_on"),
        `<div class="meta-chip-list">${it.depends_on
          .map((d) => `<button type="button" class="btn btn-sm" data-open-item="${esc(d)}">${esc(d)}</button>`)
          .join("")}</div>`,
        it.depends_on.length > 3
      );
    }
    if (it.decisions && it.decisions.length) {
      addCell(
        t("tabs.decisions_short"),
        `<div class="meta-chip-list">${it.decisions
          .map((d) => `<button type="button" class="btn btn-sm" data-open-decision="${esc(it.epic_id ? it.epic_id + "/" + d : d)}">${esc(d)}</button>`)
          .join("")}</div>`,
        it.decisions.length > 3
      );
    }
    if (it.specs && it.specs.length) {
      addCell(
        t("inspector.meta_linked_specs"),
        `<div class="meta-chip-list">${it.specs.map((s) => renderPathChip(s)).join("")}</div>`,
        true
      );
    }
    if (it.external_refs && it.external_refs.length) {
      addCell(
        t("inspector.meta_external_links"),
        it.external_refs
          .map((u) => {
            const safe = safeUrl(u, it);
            return safe ? `<a href="${esc(safe)}" target="_blank" rel="noopener noreferrer">${esc(u)}</a>` : esc(u);
          })
          .join("<br>"),
        true
      );
    }

    const liveness = evaluateCardClaimLiveness(it);
    if (it.claimed && liveness.stalled) {
      badges.push(`<span class="pill stalled-badge" title="${esc(liveness.reason)}">⚠ ${esc(liveness.longLock ? t("inspector.long_lock") : t("inspector.stalled"))}</span>`);
    }

    let claimedBannerHtml = "";
    if (it.claimed || it.session_id || it.session_tool) {
      const toolLow = String(it.session_tool || "").toLowerCase();
      const sessionActions = [];
      if (it.session_id) {
        if (toolLow === "antigravity" || !toolLow) {
          sessionActions.push(`<button type="button" class="btn btn-sm" data-copy-text="conversation://${esc(it.session_id)}">${esc(t("inspector.copy_conv_link"))}</button>`);
        }
        if (toolLow === "claude-code" || toolLow === "claude") {
          sessionActions.push(`<button type="button" class="btn btn-sm" data-copy-text="claude --resume ${esc(it.session_id)}">${esc(t("inspector.copy_claude_resume"))}</button>`);
        }
        if (toolLow === "codex") {
          sessionActions.push(`<button type="button" class="btn btn-sm" data-copy-text="codex resume ${esc(it.session_id)}">${esc(t("inspector.copy_codex_resume"))}</button>`);
        }
        sessionActions.push(`<button type="button" class="btn btn-sm" data-copy-text="${esc(it.session_id)}">${esc(t("inspector.copy_session_id"))}</button>`);
      }
      if (it.path && (toolLow === "cursor" || toolLow === "grok" || toolLow === "grok-build")) {
        const cursorUri = safeCursorFileUri(it);
        if (cursorUri) {
          sessionActions.push(`<a class="btn btn-sm" href="${esc(cursorUri)}">${esc(t("inspector.open_in_ide"))}</a>`);
        }
      }
      const sessHeader = it.session_id
        ? `<div style="margin-top:6px;font-size:12px">${esc(t("inspector.session_prefix"))} <strong>${esc(it.session_tool || "agent")}</strong>${it.chat_title ? " · " + esc(it.chat_title) : ""} · <code>${esc(it.session_id)}</code></div>`
        : "";
      const transcriptShell = RUNTIME.transcript_api && it.session_id
        ? `<div id="liveTranscriptBox" style="margin-top:10px;padding-top:10px;border-top:1px solid var(--border)">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px">
              <strong style="font-size:12px">${esc(t("inspector.live_activity_title"))}</strong>
              <button type="button" class="btn btn-sm" id="refreshTranscriptBtn">${esc(t("inspector.refresh_activity"))}</button>
            </div>
            <div id="liveTranscriptBody" style="font-size:12px;color:var(--text-secondary)">${esc(t("inspector.loading_activity"))}</div>
          </div>`
        : "";
      if (it.claimed) {
        const stallWarn = liveness.stalled
          ? `<div style="margin-top:6px;font-size:12px;color:var(--warn);font-weight:600">⚠ ${esc(liveness.reason)} — ${esc(t("inspector.reclaim_hint"))}</div>`
          : "";
        claimedBannerHtml = `<div class="claimed-banner">
          <strong>${esc(t("inspector.locked_claimed_by", { agent: it.claimed_by }))}</strong><br>
          ${esc(t("inspector.claimed_banner_body", { agent: it.claimed_by }))}
          ${stallWarn}
          ${sessHeader}
          ${sessionActions.length ? `<div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:8px">${sessionActions.join("")}</div>` : ""}
          ${transcriptShell}
        </div>`;
      } else if (it.session_id || it.session_tool) {
        claimedBannerHtml = `<div class="panel" style="margin-bottom:14px">
          <strong>${esc(t("inspector.recorded_session"))}</strong>
          ${sessHeader}
          ${sessionActions.length ? `<div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:8px">${sessionActions.join("")}</div>` : ""}
          ${transcriptShell}
        </div>`;
      }
    }

    let controlButtons = "";
    if (it.item_kind === "card") {
      if (RUNTIME.writable) {
        if (it.claimed) {
          controlButtons = `
            ${RUNTIME.board_post_api ? `<button type="button" class="btn btn-primary btn-sm" data-insp-form="message_agent">💬 ${esc(t("inspector.btn_message_agent", { agent: it.claimed_by || "agent" }))}</button>` : ""}
            ${RUNTIME.board_post_api ? `<button type="button" class="btn btn-sm" data-insp-form="discuss_board">💬 ${esc(t("inspector.btn_discuss"))}</button>` : ""}
            ${RUNTIME.card_comment_api ? `<button type="button" class="btn btn-sm" data-insp-form="comment">📝 ${esc(t("inspector.btn_comment"))}</button>` : ""}
            <button type="button" class="btn btn-sm" data-insp-form="follow_on">${esc(t("inspector.btn_add_follow_on"))}</button>
            <button type="button" class="btn btn-sm" data-insp-form="inbox">${esc(t("inspector.btn_queue_note"))}</button>
            ${it.awaiting ? `<button type="button" class="btn btn-sm" data-insp-form="answer">${esc(t("inspector.btn_answer_inbox"))}</button>` : ""}
            ${RUNTIME.card_reclaim_api && (it.status === "in_progress" || liveness.stalled) ? `<button type="button" class="btn btn-danger btn-sm" data-reclaim-card="${esc(it.uid)}">${esc(liveness.stalled ? t("inspector.btn_reclaim_stalled") : t("inspector.btn_force_release"))}</button>` : ""}
          `;
        } else {
          controlButtons = `
            ${RUNTIME.card_edit_api ? `<button type="button" class="btn btn-primary btn-sm" data-insp-form="edit">✏️ ${esc(t("inspector.btn_edit_card"))}</button>` : ""}
            ${RUNTIME.board_post_api ? `<button type="button" class="btn btn-sm" data-insp-form="discuss_board">💬 ${esc(t("inspector.btn_discuss"))}</button>` : ""}
            ${RUNTIME.card_comment_api ? `<button type="button" class="btn btn-sm" data-insp-form="comment">📝 ${esc(t("inspector.btn_comment"))}</button>` : ""}
            ${it.status === "todo" ? `<button type="button" class="btn btn-sm" data-quick-prio="${esc(it.uid)}">${esc(t("inspector.btn_prioritize_top"))}</button>` : ""}
            ${it.hold
              ? `<button type="button" class="btn btn-sm" data-clear-hold="${esc(it.uid)}">${esc(t("inspector.btn_clear_hold"))}</button>`
              : `<button type="button" class="btn btn-sm" data-insp-form="hold">${esc(t("inspector.btn_hold_card"))}</button>`}
            ${it.awaiting ? `<button type="button" class="btn btn-sm" data-insp-form="answer">${esc(t("inspector.btn_answer_question"))}</button>` : ""}
            ${(it.status === "deferred" || it.hold || wakeInfo) && !["done", "dropped", "moved"].includes(String(it.status || "").toLowerCase()) ? `<button type="button" class="btn btn-sm btn-ok" data-wake-card="${esc(it.uid)}">⚡ ${esc(t("wake.wake_to_todo_btn"))}</button><button type="button" class="btn btn-sm" data-snooze-card="${esc(it.uid)}">⏳ ${esc(t("wake.snooze_7d_btn"))}</button>${wakeInfo ? `<button type="button" class="btn btn-sm btn-quiet" data-clear-wake="${esc(it.uid)}">${esc(t("wake.clear_trigger_btn"))}</button>` : ""}` : ""}
            <button type="button" class="btn btn-sm" data-insp-form="follow_on">${esc(t("inspector.btn_add_follow_on"))}</button>
            <button type="button" class="btn btn-sm" data-insp-form="inbox">${esc(t("inspector.btn_queue_note"))}</button>
            ${RUNTIME.card_move_private_api && !it.private ? `<button type="button" class="btn btn-sm" data-insp-form="move_to_private">🔒 ${esc(t("privacy.btn_move_to_private"))}</button>` : ""}
          `;
        }
      } else {
        controlButtons = `<span class="pill" title="${esc(t("inspector.readonly_title"))}">${esc(t("inspector.readonly_mode"))}</span>`;
      }
    }

    let warningHtml = "";
    if (it.stale_evidence && it.stale_reasons && it.stale_reasons.length) {
      warningHtml = `<div class="panel" style="border-color:var(--danger);margin-bottom:14px">
        <strong style="color:var(--danger)">${esc(t("inspector.evidence_attention"))}</strong>
        <ul>${it.stale_reasons.map((r) => `<li>${esc(r)}</li>`).join("")}</ul>
      </div>`;
    }

    const actionsHtml = `<div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:14px">
      ${controlButtons}
      ${it.epic_id ? `<button type="button" class="btn btn-sm" data-jump-epic="${esc(it.epic_id)}">${esc(t("inspector.btn_open_epic"))}</button>` : ""}
      ${it.item_kind === "card" ? `<button type="button" class="btn btn-sm" data-jump-dag="${esc(it.epic_id)}">${esc(t("inspector.btn_view_dag"))}</button>` : ""}
      ${RUNTIME.writable && it.item_kind === "card" && it.epic_id ? `<button type="button" class="btn btn-sm" data-report-bug-for="${esc(it.uid)}">${esc(t("inspector.btn_report_bug"))}</button>` : ""}
      ${RUNTIME.writable && RUNTIME.card_rewind_api && it.item_kind === "card" && (it.claimed || it.status === "in_progress" || it.status === "blocked") ? `<button type="button" class="btn btn-danger btn-sm" id="inspRewindBtn">⏪ ${esc(t("rewind.btn_rewind_card"))}</button>` : ""}
      <button type="button" class="btn btn-sm" data-copy-path="${esc(it.path)}">${esc(t("inspector.btn_copy_path"))}</button>
    </div>`;

    const cardComments = Array.isArray(it.comments) ? it.comments : [];
    const commentsSectionHtml = it.item_kind === "card"
      ? `<div class="card-comments-section">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:8px">
            <strong style="font-size:13px">📝 ${esc(t("inspector.card_comments_title", { count: cardComments.length }))}</strong>
            ${RUNTIME.writable && RUNTIME.card_comment_api ? `<span style="font-size:11px;color:var(--text-muted)">${esc(t("inspector.appended_to_comments"))}</span>` : ""}
          </div>
          ${
            cardComments.length
              ? `<div class="list-stack" style="margin-bottom:10px">
                  ${cardComments
                    .map(
                      (c) => `<div class="card-comment-item">
                        <div class="card-comment-head">
                          <strong>@${esc(c.author || "unknown")}</strong>
                          <span>${esc(c.ts || "")}</span>
                        </div>
                        <div>${esc(c.text || "")}</div>
                      </div>`
                    )
                    .join("")}
                </div>`
              : `<div style="font-size:12px;color:var(--text-muted);margin-bottom:8px">${esc(t("inspector.no_comments"))}</div>`
          }
          ${
            RUNTIME.writable && RUNTIME.card_comment_api
              ? `<form id="inspInlineCommentForm" style="display:flex;gap:8px;align-items:center">
                  <input name="message" type="text" required placeholder="${esc(t("inspector.inline_comment_placeholder", { card: it.id }))}" style="flex:1;padding:6px 10px;border-radius:var(--radius-sm);border:1px solid var(--border-strong);background:var(--bg-surface)">
                  <button type="submit" class="btn btn-sm btn-primary">${esc(t("inspector.btn_comment"))}</button>
                </form>`
              : ""
          }
        </div>`
      : "";

    const linkedKey = it.epic_id ? `${it.epic_id}/${it.id}` : it.id;
    const rawLinked = [
      ...(SNAP_IDX.boardMsgsByCard.get(linkedKey) || []),
      ...(linkedKey !== it.id ? SNAP_IDX.boardMsgsByCard.get(it.id) || [] : []),
    ];
    const seenLinkedIds = new Set();
    const linkedMsgs = rawLinked.filter((m) => {
      const mid = m.id || `${m.ts}|${m.from_agent}|${m.message}`;
      if (seenLinkedIds.has(mid)) return false;
      seenLinkedIds.add(mid);
      return !m.epic || !it.epic_id || m.epic === it.epic_id;
    });
    const linkedBoardHtml = linkedMsgs.length
      ? `<div class="card-linked-msgs">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:8px">
            <strong style="font-size:13px">💬 ${esc(t("inspector.linked_board_title", { count: linkedMsgs.length }))}</strong>
            ${hasBoardTab() ? `<button type="button" class="btn btn-sm" data-kpi-jump="board">${esc(t("inspector.open_board"))}</button>` : ""}
          </div>
          <div class="list-stack" style="max-height:220px;overflow-y:auto">
            ${linkedMsgs
              .slice()
              .reverse()
              .map(
                (m) => `<div class="card-comment-item">
                  <div class="card-comment-head">
                    <span class="pill pill-kind-${esc(String(m.kind || "note").toLowerCase())}">${esc(m.kind || "note")}</span>
                    <strong>${esc(m.from_agent)}</strong> → <code>${esc(m.to || "@all")}</code>
                    <span>${esc(m.ts || "")}</span>
                  </div>
                  <div>${esc(m.message || "")}</div>
                </div>`
              )
              .join("")}
          </div>
        </div>`
      : "";

    const formHtml = renderInspectorForm(it);
    const hasMd = typeof it.markdown === "string" && it.markdown.length > 0;
    const mdHtml = hasMd
      ? renderMarkdown(it.markdown, it)
      : RUNTIME.doc_api
      ? `<div style="color:var(--text-secondary);font-size:13px">${esc(t("inspector.loading_markdown"))}</div>`
      : renderMarkdown(it.excerpt || "", it);

    const showDirtyPanel = shouldShowDirtyDiffPanel(it, liveness);
    const dirtyDiffPanelHtml = it.item_kind === "card"
      ? `<div id="inspDirtyDiffHost" ${showDirtyPanel ? "" : "hidden"}>
          <details class="dirty-diff-panel" id="inspDirtyDiffDetails">
            <summary class="dirty-diff-summary">
              <span class="dirty-diff-summary-left">
                <span class="dirty-diff-summary-caret" aria-hidden="true">▸</span>
                <span>🔍 ${esc(t("inspector.dirty_diff_title"))}</span>
              </span>
              <span class="pill">${esc(RUNTIME.dirty_diff_api ? t("inspector.dirty_diff_expand_hint") : t("audit.live_server_required"))}</span>
            </summary>
            <div class="dirty-diff-body" id="inspDirtyDiffBody">
              ${
                RUNTIME.dirty_diff_api
                  ? `<div style="font-size:12px;color:var(--text-secondary)">${esc(t("inspector.dirty_diff_loading"))}</div>`
                  : `<div class="dirty-diff-banner is-warn">${esc(t("inspector.dirty_diff_live_required"))}</div>`
              }
            </div>
          </details>
        </div>`
      : "";

    const attemptsPanelHtml = it.item_kind === "card"
      ? `<div id="inspAttemptsHost">
          <details class="dirty-diff-panel attempts-panel" id="inspAttemptsDetails">
            <summary class="dirty-diff-summary">
              <span class="dirty-diff-summary-left">
                <span class="dirty-diff-summary-caret" aria-hidden="true">▸</span>
                <span>⏪ ${esc(t("rewind.attempts_panel_title"))}</span>
              </span>
              <span class="pill">${esc(RUNTIME.card_attempts_api ? t("rewind.expand_hint") : t("audit.live_server_required"))}</span>
            </summary>
            <div class="dirty-diff-body" id="inspAttemptsBody"></div>
          </details>
        </div>`
      : "";

    const proofPanelHtml = it.item_kind === "card" ? renderProofReadinessCardPanelHtml(it, SNAP) : "";
    const bodyHtml = `${claimedBannerHtml}${actionsHtml}${formHtml}${warningHtml}${proofPanelHtml}${dirtyDiffPanelHtml}${attemptsPanelHtml}<div class="meta-grid">${metaCells.join("")}</div>${commentsSectionHtml}${linkedBoardHtml}<div class="md-body" id="inspMdBody">${mdHtml}</div>`;
    openInspector({ title: it.title, badgesHtml: badges.join(""), bodyHtml });

    let dirtyDiffLoaded = false;
    async function loadDirtyDiff(forceReload) {
      const diffBody = document.getElementById("inspDirtyDiffBody");
      if (!diffBody || !RUNTIME.dirty_diff_api) return;
      if (dirtyDiffLoaded && !forceReload) return;
      diffBody.textContent = t("inspector.dirty_diff_loading");
      try {
        const url = `${RUNTIME.dirty_diff_api}?epic=${encodeURIComponent(it.epic_id)}&card=${encodeURIComponent(it.id)}`;
        const res = await fetch(url, { cache: "no-store" });
        const data = await res.json();
        if (state.activeInspectorUid !== uid) return;
        dirtyDiffLoaded = true;
        renderDirtyDiffDom(diffBody, data, it, { onRefresh: () => loadDirtyDiff(true) });
      } catch (err) {
        if (state.activeInspectorUid !== uid) return;
        renderDirtyDiffDom(diffBody, { ok: false, decision: "load_error" }, it, { onRefresh: () => loadDirtyDiff(true) });
      }
    }
    const dirtyDetailsEl = document.getElementById("inspDirtyDiffDetails");
    if (dirtyDetailsEl && RUNTIME.dirty_diff_api) {
      dirtyDetailsEl.addEventListener("toggle", () => {
        if (dirtyDetailsEl.open) loadDirtyDiff(false);
      });
    }

    let attemptsLoaded = false;
    async function loadCardAttempts(forceReload) {
      const attBody = document.getElementById("inspAttemptsBody");
      if (!attBody) return;
      if (!RUNTIME.card_attempts_api) {
        renderCardAttemptsDom(attBody, null, it, { liveRequired: true });
        return;
      }
      if (attemptsLoaded && !forceReload) return;
      attBody.textContent = t("rewind.loading");
      try {
        const url = `${RUNTIME.card_attempts_api}?epic=${encodeURIComponent(it.epic_id)}&card=${encodeURIComponent(it.id)}`;
        const res = await fetch(url, { cache: "no-store" });
        const data = await res.json();
        if (state.activeInspectorUid !== uid) return;
        attemptsLoaded = true;
        renderCardAttemptsDom(attBody, res.ok ? data : { ok: false }, it, {
          onRefresh: () => loadCardAttempts(true),
        });
      } catch (err) {
        if (state.activeInspectorUid !== uid) return;
        renderCardAttemptsDom(attBody, { ok: false }, it, {
          onRefresh: () => loadCardAttempts(true),
        });
      }
    }
    const attemptsDetailsEl = document.getElementById("inspAttemptsDetails");
    if (attemptsDetailsEl) {
      if (!RUNTIME.card_attempts_api) {
        const attBodyInit = document.getElementById("inspAttemptsBody");
        if (attBodyInit) renderCardAttemptsDom(attBodyInit, null, it, { liveRequired: true });
      }
      attemptsDetailsEl.addEventListener("toggle", () => {
        if (attemptsDetailsEl.open) loadCardAttempts(false);
      });
    }
    const rewindBtn = document.getElementById("inspRewindBtn");
    if (rewindBtn) {
      rewindBtn.addEventListener("click", () => {
        openRewindCardModal(it, async () => {
          state.activeInspectorForm = null;
          await loadCardAttempts(true);
          openItemInspector(uid);
        });
      });
    }

    if (state.activeInspectorForm === "move_to_private" && RUNTIME.privacy_streams_api) {
      const statusEl = document.getElementById("movePrivateStreamsStatus");
      const selEl = document.getElementById("movePrivateStreamSel");
      const submitEl = document.getElementById("movePrivateSubmitBtn");
      fetch(RUNTIME.privacy_streams_api, { cache: "no-store" })
        .then((res) => res.json().then((d) => ({ ok: res.ok, data: d })))
        .then(({ ok, data }) => {
          if (state.activeInspectorUid !== uid || !selEl) return;
          const list = ok && data && Array.isArray(data.private_streams) ? data.private_streams : [];
          while (selEl.firstChild) selEl.removeChild(selEl.firstChild);
          let safeCount = 0;
          list.forEach((ps) => {
            const opt = document.createElement("option");
            opt.value = String(ps.id || "");
            const isSafe = Boolean(ps.safe_destination);
            if (isSafe) safeCount += 1;
            else opt.disabled = true;
            const titleText = String(ps.title || ps.id || "");
            const pathText = ps.path ? ` (${String(ps.path)})` : "";
            const suffix = isSafe ? "" : ` ${t("privacy.move_unsafe_suffix")}`;
            opt.textContent = `${titleText}${pathText}${suffix}`;
            selEl.appendChild(opt);
          });
          if (safeCount > 0) {
            const firstSafe = Array.from(selEl.options || []).find((o) => !o.disabled);
            if (firstSafe) selEl.value = firstSafe.value;
            selEl.disabled = false;
            if (submitEl) submitEl.disabled = false;
            if (statusEl) statusEl.textContent = "";
          } else {
            selEl.disabled = true;
            if (submitEl) submitEl.disabled = true;
            if (statusEl) statusEl.textContent = t("privacy.move_no_safe_streams");
          }
        })
        .catch(() => {
          if (state.activeInspectorUid !== uid || !statusEl) return;
          statusEl.textContent = t("privacy.move_unreachable");
        });
    }

    if (!hasMd && RUNTIME.doc_api) {
      loadDocMarkdown({ uid: it.uid, path: it.path || it.rel_path }).then((docData) => {
        if (!docData || state.activeInspectorUid !== uid) return;
        it.markdown = docData.markdown;
        const mdEl = document.getElementById("inspMdBody");
        if (mdEl) mdEl.innerHTML = renderMarkdown(docData.markdown, it);
        const editScopeEl = document.getElementById("editCardScopeInput");
        if (editScopeEl && !editScopeEl.dataset.dirty) {
          const parsedScope = extractScopeFromMarkdown(docData.markdown);
          if (parsedScope) editScopeEl.value = parsedScope;
        }
        const dirtyHost = document.getElementById("inspDirtyDiffHost");
        if (dirtyHost && dirtyHost.hidden && shouldShowDirtyDiffPanel(it, liveness)) {
          dirtyHost.hidden = false;
        }
      });
    }

    async function loadTranscript() {
      const box = document.getElementById("liveTranscriptBody");
      if (!box || !RUNTIME.transcript_api) return;
      box.textContent = t("inspector.loading_activity");
      try {
        const res = await fetch(`${RUNTIME.transcript_api}?uid=${encodeURIComponent(it.uid)}&limit=12`, { cache: "no-store" });
        const data = await res.json();
        if (!res.ok || !data.available) {
          box.textContent = (data && (data.hint || data.message)) || t("inspector.no_live_transcript");
          return;
        }
        if (!data.events || !data.events.length) {
          box.textContent = t("inspector.transcript_empty");
          return;
        }
        box.innerHTML = `<div class="list-stack" style="max-height:200px;overflow-y:auto">
          ${data.events
            .map(
              (ev) => `<div style="padding:6px 8px;border-radius:6px;background:var(--bg-surface);border:1px solid var(--border)">
                <span class="pill pill-mono">${esc(ev.role)}</span>
                ${ev.timestamp ? `<span style="font-size:11px;color:var(--text-muted);margin-left:6px">${esc(ev.timestamp)}</span>` : ""}
                <div style="margin-top:3px;color:var(--text-primary)">${esc(ev.summary)}</div>
              </div>`
            )
            .join("")}
        </div>`;
      } catch (err) {
        box.textContent = t("inspector.transcript_error");
      }
    }
    const refTBtn = document.getElementById("refreshTranscriptBtn");
    if (refTBtn) {
      refTBtn.addEventListener("click", loadTranscript);
      loadTranscript();
    }

    const editScopeEl = document.getElementById("editCardScopeInput");
    if (editScopeEl) {
      editScopeEl.addEventListener("input", () => {
        editScopeEl.dataset.dirty = "1";
      });
    }

    const inlineCommentForm = document.getElementById("inspInlineCommentForm");
    if (inlineCommentForm && RUNTIME.card_comment_api) {
      inlineCommentForm.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        const fd = new FormData(inlineCommentForm);
        const msg = String(fd.get("message") || "").trim();
        if (!msg) return;
        try {
          const { res, data } = await apiPostJson(RUNTIME.card_comment_api, {
            epic_id: it.epic_id,
            card_id: it.id,
            author: getLocalHandle(),
            message: msg,
          });
          if (!res.ok) {
            showToast(data.message || data.error || t("inspector.comment_failed"), "error");
            return;
          }
          await _applyControlResponse(data, it.epic_id);
          openItemInspector(uid);
        } catch (err) {
          showToast(t("inspector.comment_unreachable"), "error");
        }
      });
    }

    const formEl = document.getElementById("inspActionForm");
    if (formEl) {
      formEl.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        const fd = new FormData(formEl);
        const act = formEl.dataset.formAction;
        if (act === "card_edit") {
          const endpoint = RUNTIME.card_edit_api || "/api/card/edit";
          const prioRaw = String(fd.get("priority") || "").trim();
          const bodyPayload = {
            epic_id: it.epic_id,
            card_id: it.id,
            by: getLocalHandle(),
            title: String(fd.get("title") || "").trim(),
            scope: String(fd.get("scope") || "").trim(),
            priority: prioRaw === "" ? null : parseInt(prioRaw, 10),
            stage: String(fd.get("stage") || "").trim(),
            tags: String(fd.get("tags") || "").trim(),
            depends_on: String(fd.get("depends_on") || "").trim(),
            owns_paths: String(fd.get("owns_paths") || "").trim(),
            hold: fd.get("hold") === "on",
            hold_reason: String(fd.get("hold_reason") || "").trim(),
          };
          try {
            const { res, data } = await apiPostJson(endpoint, bodyPayload);
            if (!res.ok) {
              showToast(data.message || data.error || t("inspector.edit_failed"), "error");
              return;
            }
            await _applyControlResponse(data, it.epic_id);
            state.activeInspectorForm = null;
            openItemInspector(uid);
          } catch (err) {
            showToast(t("inspector.edit_unreachable"), "error");
          }
          return;
        }
        if (act === "message_agent" || act === "discuss_board") {
          const endpoint = RUNTIME.board_post_api || "/api/board/post";
          const ident = getLocalIdentity();
          const isMsgAgent = act === "message_agent";
          const bodyPayload = {
            from_agent: ident.handle,
            uid: ident.uid,
            to: String(fd.get("to") || "@all").trim() || "@all",
            kind: isMsgAgent ? "directive" : String(fd.get("kind") || "note").trim(),
            message: String(fd.get("message") || "").trim(),
            epic: it.epic_id || "",
            card: it.id || "",
            priority: isMsgAgent ? "high" : "",
            sender_type: ident.role === "leader" ? "human_owner" : "human_collaborator",
          };
          try {
            const { res, data } = await apiPostJson(endpoint, bodyPayload);
            if (!res.ok) {
              showToast(data.message || data.error || t("inspector.board_post_failed"), "error");
              return;
            }
            if (data.board) {
              SNAP.board = data.board;
              rebuildSnapIndex(SNAP);
              updateHeader();
            }
            state.activeInspectorForm = null;
            openItemInspector(uid);
            showToast(t("inspector.board_posted_to", { target: bodyPayload.to }), "ok");
          } catch (err) {
            showToast(t("inspector.board_post_unreachable"), "error");
          }
          return;
        }
        if (act === "card_comment") {
          const endpoint = RUNTIME.card_comment_api || "/api/card/comment";
          try {
            const { res, data } = await apiPostJson(endpoint, {
              epic_id: it.epic_id,
              card_id: it.id,
              author: getLocalHandle(),
              message: String(fd.get("message") || "").trim(),
            });
            if (!res.ok) {
              showToast(data.message || data.error || t("inspector.comment_failed"), "error");
              return;
            }
            await _applyControlResponse(data, it.epic_id);
            state.activeInspectorForm = null;
            openItemInspector(uid);
          } catch (err) {
            showToast(t("inspector.comment_unreachable"), "error");
          }
          return;
        }
        if (act === "move_to_private") {
          const confirmChk = document.getElementById("movePrivateConfirmChk");
          if (confirmChk && !confirmChk.checked) {
            showToast(t("privacy.move_confirm_required"), "warn");
            return;
          }
          const targetStreamId = String(fd.get("target_stream_id") || "").trim();
          if (!targetStreamId) return;
          const endpoint = RUNTIME.card_move_private_api || "/api/card/move-to-private";
          try {
            const { res, data } = await apiPostJson(endpoint, {
              epic_id: it.epic_id,
              card_id: it.id,
              target_stream_id: targetStreamId,
              confirm: true,
              by: getLocalHandle(),
            });
            if (!res.ok) {
              showToast(data.message || data.error || t("privacy.move_failed"), "error");
              return;
            }
            await _applyControlResponse(data, it.epic_id);
            state.activeInspectorForm = null;
            if (!(data && (data.message || (data.result && data.result.message)))) {
              showToast(t("privacy.move_success", { card: it.id, stream: targetStreamId }), "ok");
            }
            const newUid = (data && data.result && data.result.uid) || "";
            if (newUid && itemByUid(newUid)) {
              openItemInspector(newUid);
            } else if (inspectorDialog && inspectorDialog.open) {
              inspectorDialog.close();
            }
          } catch (err) {
            showToast(t("privacy.move_unreachable"), "error");
          }
          return;
        }
        let payload = {};
        if (act === "add_follow_on") {
          payload = { epic_id: it.epic_id, after_card_id: it.id, title: fd.get("title"), scope: fd.get("scope") };
        } else if (act === "queue_inbox") {
          payload = { epic_id: it.epic_id, card_id: it.id, kind: "directive", message: fd.get("message") };
        } else if (act === "set_hold") {
          payload = { epic_id: it.epic_id, card_id: it.id, hold: true, reason: fd.get("reason") };
        } else if (act === "answer_awaiting") {
          payload = { epic_id: it.epic_id, card_id: it.id, answer: fd.get("answer") };
        }
        const ok = await executeControlAction(act, payload);
        if (ok) {
          state.activeInspectorForm = null;
          openItemInspector(uid);
        }
      });
    }
  }

  async function loadTemplatesCatalog() {
    if (state.templatesCatalog) return state.templatesCatalog;
    if (!RUNTIME.templates_api) return { templates: [], blueprints: [] };
    state.templatesLoading = true;
    try {
      const res = await fetch(RUNTIME.templates_api, { cache: "no-store" });
      const data = await res.json();
      if (res.ok && data) {
        state.templatesCatalog = {
          templates: Array.isArray(data.templates) ? data.templates : [],
          blueprints: Array.isArray(data.blueprints) ? data.blueprints : [],
        };
      }
    } catch (e) {
    } finally {
      state.templatesLoading = false;
    }
    return state.templatesCatalog || { templates: [], blueprints: [] };
  }

  function openQuickAddModal(opts) {
    const options = opts || {};
    const epics = getSortedEpics(SNAP.epics || [], "newest");
    const wchStreams = (SNAP.streams || []).filter((s) => s.kind === "markdown_table");
    const ideasEpic = epics.find((e) => e.category === "ideas") || epics[0];
    const activeEpic = epics.find((e) => e.health === "active" || e.health === "attention") || epics[0];
    const defaultKind = options.defaultKind || "bug";
    const defaultEpicId = options.epicId || (defaultKind === "idea" ? (ideasEpic && ideasEpic.id) : (activeEpic && activeEpic.id)) || "";
    const relatedCardUid = options.relatedUid || "";
    const insertPosTpl = _HAS_DOCUMENT ? document.getElementById("qaInsertPositionTemplate") : null;
    const insertPosRowHtml = insertPosTpl
      ? insertPosTpl.innerHTML
      : `<label id="qaInsertPosRow">
          <div class="meta-cell-label" style="margin-bottom:4px">${esc(t("quick_add.insert_position"))}</div>
          <select name="insert_position" id="qaInsertPosSel">
            <option value="bottom" selected>${esc(t("quick_add.insert_bottom"))}</option>
            <option value="top">${esc(t("quick_add.insert_top"))}</option>
          </select>
        </label>`;
    const cachedCat = state.templatesCatalog || { templates: [], blueprints: [] };
    const buildTemplateOptionsHtml = (tpls) => [
      `<option value="">${esc(t("quick_add.blank_card"))}</option>`,
      ...(tpls || []).map(
        (tpl) => `<option value="${esc(tpl.name)}">${esc(tpl.title || tpl.name)} [${esc(tpl.stage || "S1")}${tpl.kind ? " · " + esc(tpl.kind) : ""}]</option>`
      ),
    ].join("");
    const buildBlueprintBoxHtml = (bps) => {
      if (!RUNTIME.apply_blueprint_api || !bps || !bps.length) return "";
      return `
        <div class="qa-blueprint-box" id="qaBlueprintBox">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:8px">
            <strong style="font-size:13px">${esc(t("quick_add.apply_loop_blueprint"))}</strong>
            <span class="pill">${esc(t("quick_add.available_count", { count: bps.length }))}</span>
          </div>
          <form class="inline-form" id="qaBlueprintApplyForm">
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px">
              <label>
                <div class="meta-cell-label" style="margin-bottom:4px">${esc(t("quick_add.blueprint_label"))}</div>
                <select name="blueprint" id="qaBlueprintSel">
                  ${bps.map((bp) => `<option value="${esc(bp.name)}">${esc(bp.title || bp.name)} (${esc(t("common.cards_count", { count: bp.card_count || 0 }))})</option>`).join("")}
                </select>
              </label>
              <label>
                <div class="meta-cell-label" style="margin-bottom:4px">${esc(t("quick_add.target_epic"))}</div>
                <select name="epic_id" id="qaBlueprintEpicSel">
                  ${epics.map((e) => `<option value="${esc(e.id)}" ${e.id === defaultEpicId ? "selected" : ""}>${esc(e.id)} — ${esc(e.title.slice(0, 36))}</option>`).join("")}
                </select>
              </label>
            </div>
            <div id="qaBlueprintMeta" style="font-size:12px;color:var(--text-secondary)"></div>
            <div id="qaBlueprintVarsHost"></div>
            <div style="display:flex;gap:8px">
              <button type="submit" class="btn btn-sm btn-primary">${esc(t("quick_add.apply_blueprint_btn"))}</button>
            </div>
          </form>
        </div>`;
    };
    const bodyHtml = `
      <form class="inline-form" id="quickAddForm">
        ${
          RUNTIME.templates_api
            ? `<label id="qaTemplateRow">
                <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:4px">
                  <span class="meta-cell-label">${esc(t("quick_add.from_template"))}</span>
                  <button type="button" class="btn btn-sm" id="qaApplyTemplateForceBtn" hidden>${esc(t("quick_add.apply_template_fields"))}</button>
                </div>
                <select name="template" id="qaTemplateSel">
                  ${buildTemplateOptionsHtml(cachedCat.templates)}
                </select>
                <div id="qaTemplateDesc" style="font-size:11.5px;color:var(--text-secondary);margin-top:3px"></div>
              </label>`
            : ""
        }
        <label>
          <div class="meta-cell-label" style="margin-bottom:4px">${esc(t("quick_add.action_type"))}</div>
          <select name="kind" id="qaKindSel">
            <option value="bug" ${defaultKind === "bug" ? "selected" : ""}>${esc(t("quick_add.kind_bug"))}</option>
            <option value="idea" ${defaultKind === "idea" ? "selected" : ""}>${esc(t("quick_add.kind_idea"))}</option>
            <option value="card" ${defaultKind === "card" ? "selected" : ""}>${esc(t("quick_add.kind_card"))}</option>
            <option value="inbox" ${defaultKind === "inbox" ? "selected" : ""}>${esc(t("quick_add.kind_inbox"))}</option>
            ${wchStreams.length ? `<option value="watchlist" ${defaultKind === "watchlist" ? "selected" : ""}>${esc(t("quick_add.kind_watchlist"))}</option>` : ""}
          </select>
        </label>
        <label id="qaEpicRow">
          <div class="meta-cell-label" style="margin-bottom:4px">${esc(t("quick_add.target_epic"))}</div>
          <select name="epic_id" id="qaEpicSel">
            ${epics.map((e) => `<option value="${esc(e.id)}" ${e.id === defaultEpicId ? "selected" : ""}>${esc(e.id)} — ${esc(e.title.slice(0, 48))}</option>`).join("")}
          </select>
        </label>
        <label id="qaStageRow" hidden>
          <div class="meta-cell-label" style="margin-bottom:4px">${esc(t("inspector.meta_stage"))}</div>
          <input name="stage" id="qaStageInput" type="text" value="S1" placeholder="S1, S2, BUG, …">
        </label>
        <label id="qaSeverityRow">
          <div class="meta-cell-label" style="margin-bottom:4px">${esc(t("quick_add.bug_severity"))}</div>
          <select name="severity" id="qaSeveritySel">
            <option value="P0">${esc(t("quick_add.sev_p0"))}</option>
            <option value="P1" selected>${esc(t("quick_add.sev_p1"))}</option>
            <option value="P2">${esc(t("quick_add.sev_p2"))}</option>
            <option value="P3">${esc(t("quick_add.sev_p3"))}</option>
          </select>
        </label>
        ${insertPosRowHtml}
        <label id="qaTitleRow">
          <div class="meta-cell-label" style="margin-bottom:4px">${esc(t("quick_add.title_label"))}</div>
          <input name="title" id="qaTitleInput" type="text" required autofocus placeholder="${esc(defaultKind === "bug" ? t("quick_add.title_placeholder_bug") : t("quick_add.title_placeholder_default"))}">
        </label>
        <label id="qaUrlRow" hidden>
          <div class="meta-cell-label" style="margin-bottom:4px">${esc(t("quick_add.url_label"))}</div>
          <input name="url" type="url" placeholder="https://…">
        </label>
        <label>
          <div class="meta-cell-label" style="margin-bottom:4px">${esc(t("quick_add.details_label"))}</div>
          <textarea name="details" id="qaDetailsInput" placeholder="${esc(t("quick_add.details_placeholder"))}">${relatedCardUid ? esc(t("quick_add.found_while_reviewing", { uid: relatedCardUid })) + "\n" : ""}</textarea>
        </label>
        <label id="qaTagsRow">
          <div class="meta-cell-label" style="margin-bottom:4px">${esc(t("quick_add.tags_label"))}</div>
          <input name="tags" id="qaTagsInput" type="text" placeholder="bug, ux, security">
        </label>
        <div style="display:flex;gap:8px">
          <button type="submit" class="btn btn-primary">${esc(t("quick_add.save_btn"))}</button>
        </div>
      </form>
      <div id="qaBlueprintContainer">${buildBlueprintBoxHtml(cachedCat.blueprints)}</div>
    `;
    openInspector({
      title: defaultKind === "bug" ? t("quick_add.title_bug") : t("quick_add.title_default"),
      badgesHtml: defaultKind === "bug" ? `<span class="pill pill-bug">BUG</span><span class="pill pill-writable">${esc(t("quick_add.atomic_write"))}</span>` : `<span class="pill pill-writable">${esc(t("quick_add.atomic_write"))}</span>`,
      bodyHtml,
    });
    if (insertPosTpl) applyStaticI18n(document.getElementById("qaInsertPosRow"));
    const kindSel = document.getElementById("qaKindSel");
    const epicSel = document.getElementById("qaEpicSel");
    const sevSel = document.getElementById("qaSeveritySel");
    const stageRow = document.getElementById("qaStageRow");
    const stageInput = document.getElementById("qaStageInput");
    const titleInput = document.getElementById("qaTitleInput");
    const detailsInput = document.getElementById("qaDetailsInput");
    const tagsInput = document.getElementById("qaTagsInput");
    const tplSel = document.getElementById("qaTemplateSel");
    const tplDesc = document.getElementById("qaTemplateDesc");
    const tplForceBtn = document.getElementById("qaApplyTemplateForceBtn");
    const insertPosRow = document.getElementById("qaInsertPosRow");
    const insertPosSel = document.getElementById("qaInsertPosSel");
    let userTouchedInsertPos = false;
    let userTouchedDetails = false;

    [titleInput, detailsInput, tagsInput, stageInput].forEach((inp) => {
      if (inp) {
        inp.addEventListener("input", () => {
          userTouchedDetails = true;
          if (tplForceBtn && tplSel && tplSel.value) tplForceBtn.hidden = false;
        });
      }
    });

    const syncInsertPosForSeverity = () => {
      if (!insertPosSel || userTouchedInsertPos) return;
      if (kindSel.value === "bug" && sevSel && sevSel.value === "P0") {
        insertPosSel.value = "top";
      } else {
        insertPosSel.value = "bottom";
      }
    };
    const syncFields = () => {
      const k = kindSel.value;
      document.getElementById("qaEpicRow").hidden = k === "watchlist";
      document.getElementById("qaSeverityRow").hidden = k !== "bug";
      if (stageRow) stageRow.hidden = k !== "card";
      if (insertPosRow) insertPosRow.hidden = k !== "bug" && k !== "card";
      document.getElementById("qaUrlRow").hidden = k !== "watchlist";
      document.getElementById("qaTagsRow").hidden = k === "inbox" || k === "watchlist";
      if (!options.epicId) {
        if (k === "idea" && ideasEpic) epicSel.value = ideasEpic.id;
        else if ((k === "bug" || k === "card") && activeEpic) epicSel.value = activeEpic.id;
      }
      syncInsertPosForSeverity();
    };
    const applyTemplateSelection = (forceOverwrite) => {
      if (!tplSel) return;
      const tName = tplSel.value;
      const tpls = (state.templatesCatalog && state.templatesCatalog.templates) || [];
      const tpl = tpls.find((x) => x.name === tName) || null;
      if (!tpl) {
        if (tplDesc) tplDesc.textContent = "";
        if (tplForceBtn) tplForceBtn.hidden = true;
        return;
      }
      if (tplDesc) {
        const reqMods = (tpl.required_modules || []).length ? ` · ${t("quick_add.requires_module", { modules: tpl.required_modules.join(", ") })}` : "";
        tplDesc.textContent = `${tpl.description || ""}${reqMods}`;
      }
      if (userTouchedDetails && !forceOverwrite) {
        if (tplForceBtn) tplForceBtn.hidden = false;
        showToast(t("quick_add.kept_manual_edits"), "info");
        return;
      }
      if (tplForceBtn) tplForceBtn.hidden = true;
      kindSel.value = tpl.kind === "bug" ? "bug" : "card";
      if (stageInput) stageInput.value = tpl.stage || (tpl.kind === "bug" ? "BUG" : "S1");
      if (titleInput) titleInput.value = tpl.title || "";
      const scopeParts = [];
      if (tpl.scope) scopeParts.push(String(tpl.scope).trim());
      else if (tpl.description) scopeParts.push(String(tpl.description).trim());
      if (tpl.acceptance) scopeParts.push(`Acceptance:\n${String(tpl.acceptance).trim()}`);
      if (detailsInput) detailsInput.value = scopeParts.join("\n\n");
      if (tagsInput) tagsInput.value = Array.isArray(tpl.tags) ? tpl.tags.join(", ") : "";
      userTouchedDetails = false;
      syncFields();
    };
    if (tplSel) {
      tplSel.addEventListener("change", () => applyTemplateSelection(false));
    }
    if (tplForceBtn) {
      tplForceBtn.addEventListener("click", () => applyTemplateSelection(true));
    }
    if (insertPosSel) {
      insertPosSel.addEventListener("change", () => {
        userTouchedInsertPos = true;
      });
    }
    if (sevSel) {
      sevSel.addEventListener("change", () => {
        if (sevSel.value === "P0" && insertPosSel) {
          insertPosSel.value = "top";
          userTouchedInsertPos = false;
        } else {
          syncInsertPosForSeverity();
        }
      });
    }
    kindSel.addEventListener("change", syncFields);
    syncFields();

    const bindBlueprintForm = () => {
      const bpSel = document.getElementById("qaBlueprintSel");
      const bpMeta = document.getElementById("qaBlueprintMeta");
      const bpVarsHost = document.getElementById("qaBlueprintVarsHost");
      const bpForm = document.getElementById("qaBlueprintApplyForm");
      const bps = (state.templatesCatalog && state.templatesCatalog.blueprints) || [];
      const syncBpDetails = () => {
        if (!bpSel) return;
        const bp = bps.find((x) => x.name === bpSel.value);
        if (!bp) return;
        if (bpMeta) {
          const reqMods = (bp.required_modules || []).length ? ` · ${t("quick_add.modules_prefix", { modules: bp.required_modules.join(", ") })}` : "";
          bpMeta.textContent = `${bp.description || ""}${reqMods}`;
        }
        if (bpVarsHost) {
          const reqVars = Array.isArray(bp.required_vars) ? bp.required_vars : [];
          const defVars = (bp.vars && typeof bp.vars === "object") ? bp.vars : {};
          const allVarNames = Array.from(new Set([...reqVars, ...Object.keys(defVars)]));
          bpVarsHost.innerHTML = allVarNames.length
            ? `<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:8px">
                ${allVarNames
                  .map(
                    (vn) => `<label>
                      <div class="meta-cell-label" style="margin-bottom:3px">${esc(vn)}${reqVars.includes(vn) ? " *" : ""}</div>
                      <input type="text" data-bp-var="${esc(vn)}" value="${esc(defVars[vn] || "")}" ${reqVars.includes(vn) ? "required" : ""} placeholder="${esc(t("quick_add.bp_var_placeholder", { name: vn }))}">
                    </label>`
                  )
                  .join("")}
              </div>`
            : "";
        }
      };
      if (bpSel) {
        bpSel.addEventListener("change", syncBpDetails);
        syncBpDetails();
      }
      if (bpForm && RUNTIME.apply_blueprint_api) {
        bpForm.addEventListener("submit", async (ev) => {
          ev.preventDefault();
          const fd = new FormData(bpForm);
          const variables = {};
          bpForm.querySelectorAll("[data-bp-var]").forEach((inp) => {
            if (inp.value.trim()) variables[inp.dataset.bpVar] = inp.value.trim();
          });
          try {
            const { res, data } = await apiPostJson(RUNTIME.apply_blueprint_api, {
              blueprint: fd.get("blueprint"),
              epic_id: fd.get("epic_id"),
              variables,
            });
            if (!res.ok) {
              showToast(data.message || data.error || t("quick_add.blueprint_failed"), "error");
              return;
            }
            await _applyControlResponse(data, fd.get("epic_id"));
            if (inspectorDialog.open) inspectorDialog.close();
            showToast(t("quick_add.blueprint_applied", { blueprint: fd.get("blueprint"), epic: fd.get("epic_id") }), "ok");
          } catch (err) {
            showToast(t("quick_add.blueprint_unreachable"), "error");
          }
        });
      }
    };
    bindBlueprintForm();

    if (RUNTIME.templates_api && !state.templatesCatalog) {
      loadTemplatesCatalog().then((cat) => {
        if (!inspectorDialog.open) return;
        const selEl = document.getElementById("qaTemplateSel");
        if (selEl) selEl.innerHTML = buildTemplateOptionsHtml(cat.templates);
        const bpCont = document.getElementById("qaBlueprintContainer");
        if (bpCont) {
          bpCont.innerHTML = buildBlueprintBoxHtml(cat.blueprints);
          bindBlueprintForm();
        }
      });
    }

    document.getElementById("quickAddForm").addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const fd = new FormData(ev.target);
      const kind = fd.get("kind");
      const insertPos = String(fd.get("insert_position") || "bottom");
      const chosenTpl = String(fd.get("template") || "").trim();
      let ok = null;
      if (kind === "bug") {
        const req = {
          epic_id: fd.get("epic_id"),
          title: fd.get("title"),
          kind: "bug",
          severity: fd.get("severity") || "P1",
          stage: "BUG",
          status: "todo",
          insert_position: insertPos,
          scope: fd.get("details") || fd.get("title"),
          tags: fd.get("tags") || "bug",
          related: relatedCardUid ? [relatedCardUid] : [],
        };
        if (chosenTpl) req.template = chosenTpl;
        ok = await quickAddCardRequest(req);
      } else if (kind === "idea") {
        ok = await quickAddCardRequest({
          epic_id: fd.get("epic_id"),
          title: fd.get("title"),
          stage: "IDE",
          status: "deferred",
          insert_position: "bottom",
          scope: fd.get("details") || fd.get("title"),
          tags: fd.get("tags") || "idea,deferred",
        });
      } else if (kind === "card") {
        const req = {
          epic_id: fd.get("epic_id"),
          title: fd.get("title"),
          stage: String(fd.get("stage") || "S1").trim() || "S1",
          status: "todo",
          insert_position: insertPos,
          scope: fd.get("details") || fd.get("title"),
          tags: fd.get("tags") || "",
        };
        if (chosenTpl) req.template = chosenTpl;
        ok = await quickAddCardRequest(req);
      } else if (kind === "inbox") {
        ok = await executeControlAction("queue_inbox", {
          epic_id: fd.get("epic_id"),
          kind: "directive",
          message: `${fd.get("title")}${fd.get("details") ? ": " + fd.get("details") : ""}`,
        });
      } else if (kind === "watchlist" && wchStreams.length) {
        ok = await executeControlAction("add_watchlist_row", {
          stream_id: wchStreams[0].id,
          item: fd.get("title"),
          url: fd.get("url") || "",
          notes: fd.get("details") || t("quick_add.default_watchlist_note"),
        });
      }
      if (ok && inspectorDialog.open) inspectorDialog.close();
    });
  }

  // --- Custom Stream Manager (S2-03: + New Stream & Delete/Reassign Modals) ---
  const STREAM_SLUG_RE = /^[a-z][a-z0-9_-]{1,31}$/;
  const STREAM_HEX_COLOR_RE = /^#[0-9a-fA-F]{6}$/;
  const EPIC_BACKED_STREAM_KINDS = new Set(["epic_stream", "epics_dir", "epics_list", "eos_epics"]);
  const CUSTOM_STREAM_PALETTE = [
    "#2563eb",
    "#0ea5e9",
    "#0d9488",
    "#059669",
    "#9333ea",
    "#4f46e5",
    "#db2777",
    "#d97706",
    "#dc2626",
    "#64748b",
  ];
  const STREAM_TRASH_ICON_SVG =
    '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="3 6 5 6 21 6"></polyline><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"></path><path d="M10 11v6"></path><path d="M14 11v6"></path><path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"></path></svg>';

  function slugifyStreamId(title) {
    let slug = String(title || "")
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "");
    if (!slug || !/^[a-z]/.test(slug)) {
      slug = slug ? `s-${slug}` : "stream";
    }
    slug = slug.slice(0, 32).replace(/[-_]+$/g, "");
    if (slug.length < 2) {
      slug = `${slug}-stream`.slice(0, 32);
    }
    return slug;
  }

  function isStreamDeletable(stream) {
    return Boolean(stream && stream.deletable === true);
  }

  function getDefaultStreamColor(existingStreams) {
    const idx = Array.isArray(existingStreams) ? existingStreams.length : 0;
    return CUSTOM_STREAM_PALETTE[idx % CUSTOM_STREAM_PALETTE.length];
  }

  function getEligibleReassignTargetStreams(streams, epics, sourceStreamId) {
    const epicList = Array.isArray(epics) ? epics : null;
    const list = (Array.isArray(streams) ? streams : []).filter((s) => {
      if (!s || !s.id || s.id === sourceStreamId) return false;
      if (!EPIC_BACKED_STREAM_KINDS.has(String(s.kind || ""))) return false;
      if (epicList) {
        return epicList.some((e) => e && e.stream_id === s.id);
      }
      return true;
    });
    return list.slice().sort((a, b) => {
      if (a.id === "epics" && b.id !== "epics") return -1;
      if (b.id === "epics" && a.id !== "epics") return 1;
      return 0;
    });
  }

  function countStreamCardsForDelete(stream, items) {
    if (!stream || !stream.id) return { cardCount: 0, activeCards: [] };
    const streamItems = (Array.isArray(items) ? items : []).filter((it) => it && it.stream_id === stream.id);
    const cardCount = Math.max(streamItems.length, Number(stream.item_count || 0) || 0);
    const activeCards = streamItems.filter(
      (it) => it.item_kind === "card" && (it.status === "in_progress" || Boolean(it.claimed) || Boolean(it.claimed_by))
    );
    return { cardCount, activeCards };
  }

  function formatStreamCreateSuccessToast(streamTitle) {
    return t("kanban.stream_created_toast", { title: streamTitle || "" }).trim();
  }

  function formatStreamDeleteSuccessToast(streamTitle, data, opts) {
    const options = opts || {};
    const action = options.card_action || (data && data.card_action) || "";
    if (action === "reassign" || (data && data.target_stream_id)) {
      const movedCount = Array.isArray(data && data.moved_cards)
        ? data.moved_cards.length
        : Number(options.cardCount || 0) || 0;
      const targetName = options.targetStreamTitle || (data && data.target_stream_id) || t("kanban.target_stream_fallback");
      return t("kanban.stream_deleted_reassigned_toast", {
        title: streamTitle,
        count: movedCount,
        target: targetName,
      });
    }
    if (action === "archive_config_only" || (data && data.files_preserved && Number(options.cardCount || (data && data.card_count) || 0) > 0)) {
      return t("kanban.stream_removed_preserved_toast", { title: streamTitle });
    }
    return t("kanban.stream_deleted_empty_toast", { title: streamTitle });
  }

  function closeKanbanColsMenu() {
    state.kanbanColsMenuOpen = false;
    if (!_HAS_DOCUMENT) return;
    const menu = document.getElementById("kColumnsMenu");
    const btn = document.getElementById("kColumnsBtn");
    if (menu) menu.hidden = true;
    if (btn) btn.setAttribute("aria-expanded", "false");
  }

  function removeKanbanColumnPrefKey(colKey) {
    if (!colKey) return;
    const prefs = loadKanbanColumnPrefs("stream");
    const nextOrder = prefs.order.filter((k) => k !== colKey);
    const nextHidden = prefs.hidden.filter((k) => k !== colKey);
    if (nextOrder.length !== prefs.order.length || nextHidden.length !== prefs.hidden.length) {
      saveKanbanColumnPrefs("stream", { order: nextOrder, hidden: nextHidden });
    }
  }

  function ensureStreamManagerDialog() {
    if (!_HAS_DOCUMENT) return null;
    let dlg = document.getElementById("streamManagerDialog");
    if (dlg) return dlg;
    dlg = document.createElement("dialog");
    dlg.id = "streamManagerDialog";
    dlg.className = "stream-modal-dialog";
    dlg.setAttribute("closedby", "any");
    dlg.setAttribute("aria-labelledby", "streamModalTitle");
    dlg.innerHTML = `
      <div class="stream-modal-head">
        <div>
          <div id="streamModalBadges" class="k-card-meta"></div>
          <h2 class="stream-modal-title" id="streamModalTitle">${esc(t("kanban.manage_stream"))}</h2>
        </div>
        <form method="dialog">
          <button type="submit" class="btn btn-sm" aria-label="${esc(t("kanban.close_stream_modal_aria"))}">${esc(t("common.close"))}</button>
        </form>
      </div>
      <div class="stream-modal-body" id="streamModalBody"></div>
    `;
    document.body.appendChild(dlg);
    if (!("closedBy" in HTMLDialogElement.prototype)) {
      const outside = (e) => {
        const r = dlg.getBoundingClientRect();
        return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
      };
      let pressedOutside = false;
      dlg.addEventListener("pointerdown", (e) => {
        pressedOutside = outside(e);
      });
      dlg.addEventListener("pointerup", (e) => {
        if (pressedOutside && outside(e)) dlg.close();
      });
    }
    dlg.addEventListener("close", () => {
      dlg.returnValue = "";
    });
    return dlg;
  }

  function openStreamManagerModal({ title, badgesHtml, bodyHtml }) {
    const dlg = ensureStreamManagerDialog();
    if (!dlg) return null;
    const titleEl = document.getElementById("streamModalTitle");
    const badgesEl = document.getElementById("streamModalBadges");
    const bodyEl = document.getElementById("streamModalBody");
    if (titleEl) titleEl.textContent = title || t("kanban.manage_stream");
    if (badgesEl) badgesEl.innerHTML = badgesHtml || "";
    if (bodyEl) {
      bodyEl.innerHTML = bodyHtml || "";
      bodyEl.scrollTop = 0;
    }
    if (typeof dlg.showModal === "function" && !dlg.open) {
      dlg.showModal();
    }
    return dlg;
  }

  async function applyStreamMutationSnapshot(data) {
    if (data && data.snapshot) {
      SNAP = data.snapshot;
      rebuildSnapIndex(SNAP);
      syncQueueRevsFromSnapshot(SNAP);
      updateHeader();
      renderActiveTab();
      return;
    }
    await refreshSnapshot(true);
  }

  function openCreateStreamModal() {
    if (!RUNTIME || !RUNTIME.writable || !RUNTIME.stream_create_api) {
      showToast(t("kanban.create_stream_readonly"), "warn");
      return;
    }
    closeKanbanColsMenu();
    const defaultColor = getDefaultStreamColor(SNAP.streams || []);
    const bodyHtml = `
      <form class="inline-form stream-modal-form" id="createStreamForm" novalidate>
        <div id="smFormError" class="sm-error-banner" role="alert" hidden></div>
        <label>
          <div class="sm-field-head">
            <span class="meta-cell-label">${esc(t("kanban.stream_name_label"))}</span>
            <span class="sm-slug-preview" id="smSlugPreview">id: stream</span>
          </div>
          <input type="text" id="smTitleInput" name="title" required maxlength="120" autofocus placeholder="${esc(t("kanban.stream_name_placeholder"))}">
        </label>
        <label>
          <div class="sm-field-head">
            <span class="meta-cell-label">${esc(t("kanban.stream_id_label"))}</span>
          </div>
          <input type="text" id="smIdInput" name="id" maxlength="32" placeholder="${esc(t("kanban.stream_id_placeholder"))}">
          <div class="sm-hint">${esc(t("kanban.stream_id_hint"))}</div>
        </label>
        <div>
          <div class="sm-field-head">
            <span class="meta-cell-label">${esc(t("kanban.stream_color_label"))}</span>
          </div>
          <div class="sm-color-row">
            <div class="sm-color-swatches" id="smColorSwatches" role="group" aria-label="${esc(t("kanban.preset_colors_aria"))}">
              ${CUSTOM_STREAM_PALETTE.map(
                (hex) =>
                  `<button type="button" class="sm-swatch-btn" data-sm-color="${esc(hex)}" aria-pressed="${hex.toLowerCase() === defaultColor.toLowerCase()}" title="${esc(hex)}" aria-label="${esc(t("kanban.select_color_aria", { color: hex }))}"><span style="background:${esc(hex)}"></span></button>`
              ).join("")}
            </div>
            <div class="sm-color-custom-wrap">
              <input type="color" id="smColorPicker" value="${esc(defaultColor)}" aria-label="${esc(t("kanban.pick_color_aria"))}">
              <input type="text" id="smColorHex" name="color" value="${esc(defaultColor)}" maxlength="7" pattern="^#[0-9a-fA-F]{6}$" aria-label="${esc(t("kanban.hex_color_aria"))}">
            </div>
          </div>
        </div>
        <label>
          <div class="sm-field-head">
            <span class="meta-cell-label">${esc(t("kanban.stream_desc_label"))}</span>
          </div>
          <textarea id="smDescInput" name="description" rows="2" placeholder="${esc(t("kanban.stream_desc_placeholder"))}"></textarea>
        </label>
        <label class="sm-toggle-card">
          <input type="checkbox" id="smPrivateChk" name="private">
          <div>
            <div class="sm-toggle-title">${esc(t("kanban.stream_private_title"))}</div>
            <div class="sm-hint">${esc(t("kanban.stream_private_hint"))} <code>.eos-local/streams/</code></div>
          </div>
        </label>
        <div class="stream-modal-foot">
          <button type="button" class="btn btn-sm" id="smCancelBtn">${esc(t("common.cancel"))}</button>
          <button type="submit" class="btn btn-sm btn-primary" id="smSubmitBtn">${esc(t("kanban.create_stream_btn"))}</button>
        </div>
      </form>
    `;
    const dlg = openStreamManagerModal({
      title: t("kanban.create_stream_title"),
      badgesHtml: `<span class="pill pill-writable">${esc(t("kanban.epic_backed_badge"))}</span><span class="pill">${esc(t("kanban.ready_quick_add_badge"))}</span>`,
      bodyHtml,
    });
    if (!dlg) return;

    const form = document.getElementById("createStreamForm");
    const errEl = document.getElementById("smFormError");
    const titleInput = document.getElementById("smTitleInput");
    const idInput = document.getElementById("smIdInput");
    const slugPreview = document.getElementById("smSlugPreview");
    const colorPicker = document.getElementById("smColorPicker");
    const colorHex = document.getElementById("smColorHex");
    const swatchBtns = Array.from(dlg.querySelectorAll("[data-sm-color]"));
    const submitBtn = document.getElementById("smSubmitBtn");
    const cancelBtn = document.getElementById("smCancelBtn");

    const showErr = (msg) => {
      if (!errEl) return;
      errEl.textContent = msg || "";
      errEl.hidden = !msg;
    };

    const syncSlugPreview = () => {
      const manual = idInput ? idInput.value.trim() : "";
      const derived = manual || slugifyStreamId(titleInput ? titleInput.value : "");
      if (slugPreview) slugPreview.textContent = `id: ${derived}`;
    };

    const applyColor = (hex) => {
      const norm = String(hex || "").trim().toLowerCase();
      if (STREAM_HEX_COLOR_RE.test(norm)) {
        if (colorPicker) colorPicker.value = norm;
        if (colorHex) colorHex.value = norm;
      }
      swatchBtns.forEach((btn) => {
        btn.setAttribute("aria-pressed", String(String(btn.dataset.smColor || "").toLowerCase() === norm));
      });
    };

    if (titleInput) {
      titleInput.addEventListener("input", () => {
        showErr("");
        syncSlugPreview();
      });
    }
    if (idInput) {
      idInput.addEventListener("input", () => {
        showErr("");
        syncSlugPreview();
      });
    }
    swatchBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        showErr("");
        applyColor(btn.dataset.smColor);
      });
    });
    if (colorPicker) {
      colorPicker.addEventListener("input", () => {
        showErr("");
        applyColor(colorPicker.value);
      });
    }
    if (colorHex) {
      colorHex.addEventListener("input", () => {
        showErr("");
        const v = colorHex.value.trim();
        if (STREAM_HEX_COLOR_RE.test(v)) {
          applyColor(v);
        } else {
          swatchBtns.forEach((btn) => btn.setAttribute("aria-pressed", "false"));
        }
      });
    }
    if (cancelBtn) {
      cancelBtn.addEventListener("click", () => dlg.close());
    }
    syncSlugPreview();

    if (form) {
      form.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        showErr("");
        const titleVal = (titleInput ? titleInput.value : "").trim();
        const customIdVal = (idInput ? idInput.value : "").trim();
        const colorVal = (colorHex ? colorHex.value : defaultColor).trim();
        const descVal = (document.getElementById("smDescInput") ? document.getElementById("smDescInput").value : "").trim();
        const isPrivate = Boolean(document.getElementById("smPrivateChk") && document.getElementById("smPrivateChk").checked);

        if (!titleVal) {
          showErr(t("kanban.err_name_required"));
          if (titleInput) titleInput.focus();
          return;
        }
        if (titleVal.length > 120) {
          showErr(t("kanban.err_name_length"));
          if (titleInput) titleInput.focus();
          return;
        }
        const effectiveSlug = customIdVal || slugifyStreamId(titleVal);
        if (!STREAM_SLUG_RE.test(effectiveSlug)) {
          showErr(t("kanban.err_id_format"));
          if (idInput) idInput.focus();
          return;
        }
        if (colorVal && !STREAM_HEX_COLOR_RE.test(colorVal)) {
          showErr(t("kanban.err_color_hex"));
          if (colorHex) colorHex.focus();
          return;
        }

        const payload = {
          title: titleVal,
          color: colorVal.toLowerCase(),
          description: descVal,
          private: isPrivate,
        };
        if (customIdVal) payload.id = customIdVal;

        if (submitBtn) {
          submitBtn.disabled = true;
          submitBtn.textContent = t("kanban.creating_btn");
        }
        try {
          const { res, data } = await apiPostJson(RUNTIME.stream_create_api, payload);
          if (!res.ok) {
            showErr((data && (data.message || data.error)) || t("kanban.err_create_failed", { status: res.status }));
            return;
          }
          dlg.close();
          if (state.kanbanStream !== "all") {
            state.kanbanStream = "all";
          }
          await applyStreamMutationSnapshot(data);
          const createdTitle = (data && data.stream && data.stream.title) || titleVal;
          showToast(formatStreamCreateSuccessToast(createdTitle), "ok");
        } catch (err) {
          showErr(t("kanban.err_create_unreachable"));
        } finally {
          if (submitBtn) {
            submitBtn.disabled = false;
            submitBtn.textContent = t("kanban.create_stream_btn");
          }
        }
      });
    }
  }

  function openDeleteStreamModal(streamId) {
    if (!RUNTIME || !RUNTIME.writable || !RUNTIME.stream_delete_api) {
      showToast(t("kanban.delete_stream_readonly"), "warn");
      return;
    }
    const stream = (SNAP.streams || []).find((s) => s && s.id === streamId) || null;
    if (!stream || !isStreamDeletable(stream)) {
      showToast(t("kanban.delete_stream_protected"), "warn");
      return;
    }
    closeKanbanColsMenu();

    const { cardCount, activeCards } = countStreamCardsForDelete(stream, SNAP.items);
    const eligibleTargets = getEligibleReassignTargetStreams(SNAP.streams, SNAP.epics, stream.id);
    const defaultAction = eligibleTargets.length > 0 ? "reassign" : "archive_config_only";
    const badges = [
      `<span class="pill">${esc(t("kanban.custom_badge"))}</span>`,
      stream.private ? `<span class="pill pill-deferred">${esc(t("common.private"))}</span>` : "",
      `<span class="pill">${esc(t("common.cards_count", { count: cardCount }))}</span>`,
    ]
      .filter(Boolean)
      .join("");

    let formBody = "";
    if (cardCount === 0) {
      formBody = `
        <div class="sm-delete-summary">
          ${t("kanban.delete_empty_confirm", { stream: `<strong>${esc(stream.title)}</strong> (<code>${esc(stream.id)}</code>)` })}
          <div class="sm-hint" style="margin-top:6px">${esc(t("kanban.delete_empty_hint"))}</div>
        </div>
        <div class="stream-modal-foot">
          <button type="button" class="btn btn-sm" id="smCancelBtn">${esc(t("common.cancel"))}</button>
          <button type="submit" class="btn btn-sm btn-danger" id="smDeleteSubmitBtn">${esc(t("kanban.delete_stream_btn"))}</button>
        </div>
      `;
    } else {
      const activeWarnHtml = activeCards.length
        ? `<div class="sm-warn-note">${t("kanban.delete_active_warn", {
            count: activeCards.length,
            cards: activeCards.slice(0, 3).map((c) => `<code>${esc(c.id)}</code>`).join(", ") + (activeCards.length > 3 ? "…" : ""),
          })}</div>`
        : "";
      formBody = `
        <div class="sm-delete-summary">
          ${t("kanban.delete_nonempty_summary", {
            title: esc(stream.title),
            id: esc(stream.id),
            count: cardCount,
          })}
        </div>
        <div class="sm-radio-stack" role="radiogroup" aria-label="${esc(t("kanban.card_handling_aria"))}">
          <label class="sm-radio-card ${eligibleTargets.length === 0 ? "is-disabled" : ""}">
            <input type="radio" name="card_action" value="reassign" ${defaultAction === "reassign" ? "checked" : ""} ${eligibleTargets.length === 0 ? "disabled" : ""}>
            <div class="sm-radio-body">
              <div class="sm-toggle-title">${esc(t("kanban.reassign_cards_label", { count: cardCount }))}</div>
              ${
                eligibleTargets.length
                  ? `<select id="smTargetStreamSel" name="target_stream_id" ${defaultAction !== "reassign" ? "disabled" : ""} aria-label="${esc(t("kanban.target_stream_aria"))}">
                      ${eligibleTargets
                        .map((tgt) => `<option value="${esc(tgt.id)}">${esc(tgt.title)} (${esc(tgt.id)})</option>`)
                        .join("")}
                    </select>`
                  : `<div class="sm-hint">${esc(t("kanban.no_reassign_targets"))}</div>`
              }
              ${activeWarnHtml}
            </div>
          </label>
          <label class="sm-radio-card">
            <input type="radio" name="card_action" value="archive_config_only" ${defaultAction === "archive_config_only" ? "checked" : ""}>
            <div class="sm-radio-body">
              <div class="sm-toggle-title">${esc(t("kanban.remove_dashboard_only"))}</div>
              <div class="sm-hint">${esc(t("kanban.remove_dashboard_hint"))}</div>
            </div>
          </label>
        </div>
        <div class="stream-modal-foot">
          <button type="button" class="btn btn-sm" id="smCancelBtn">${esc(t("common.cancel"))}</button>
          <button type="submit" class="btn btn-sm btn-danger" id="smDeleteSubmitBtn">${esc(defaultAction === "reassign" ? t("kanban.reassign_and_delete_btn") : t("kanban.remove_from_dashboard_btn"))}</button>
        </div>
      `;
    }

    const dlg = openStreamManagerModal({
      title: t("kanban.delete_stream_title", { title: stream.title }),
      badgesHtml: badges,
      bodyHtml: `<form class="inline-form stream-modal-form" id="deleteStreamForm" novalidate><div id="smFormError" class="sm-error-banner" role="alert" hidden></div>${formBody}</form>`,
    });
    if (!dlg) return;

    const form = document.getElementById("deleteStreamForm");
    const errEl = document.getElementById("smFormError");
    const cancelBtn = document.getElementById("smCancelBtn");
    const submitBtn = document.getElementById("smDeleteSubmitBtn");
    const targetSel = document.getElementById("smTargetStreamSel");
    const actionRadios = Array.from(dlg.querySelectorAll('input[name="card_action"]'));

    const showErr = (msg) => {
      if (!errEl) return;
      errEl.textContent = msg || "";
      errEl.hidden = !msg;
    };

    const getSelectedAction = () => {
      const checked = actionRadios.find((r) => r.checked);
      return checked ? checked.value : "";
    };

    const syncActionUi = () => {
      const act = getSelectedAction();
      if (targetSel) targetSel.disabled = act !== "reassign";
      if (submitBtn && cardCount > 0) {
        submitBtn.textContent = act === "reassign" ? t("kanban.reassign_and_delete_btn") : t("kanban.remove_from_dashboard_btn");
      }
    };

    actionRadios.forEach((r) => {
      r.addEventListener("change", () => {
        showErr("");
        syncActionUi();
      });
    });
    if (targetSel) {
      targetSel.addEventListener("change", () => showErr(""));
    }
    if (cancelBtn) {
      cancelBtn.addEventListener("click", () => dlg.close());
    }

    if (form) {
      form.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        showErr("");
        const payload = { stream_id: stream.id, confirm: true };
        let selectedAction = "";
        let targetStreamTitle = "";

        if (cardCount > 0) {
          selectedAction = getSelectedAction();
          if (!selectedAction) {
            showErr(t("kanban.err_choose_card_action"));
            return;
          }
          payload.card_action = selectedAction;
          if (selectedAction === "reassign") {
            const targetId = targetSel ? targetSel.value : "";
            if (!targetId) {
              showErr(t("kanban.err_select_target_stream"));
              return;
            }
            payload.target_stream_id = targetId;
            const targetRec = eligibleTargets.find((tgt) => tgt.id === targetId);
            targetStreamTitle = (targetRec && targetRec.title) || targetId;
          }
        }

        const prevLabel = submitBtn ? submitBtn.textContent : "";
        if (submitBtn) {
          submitBtn.disabled = true;
          submitBtn.textContent = t("kanban.deleting_btn");
        }
        try {
          const { res, data } = await apiPostJson(RUNTIME.stream_delete_api, payload);
          if (!res.ok) {
            showErr((data && (data.message || data.error)) || t("kanban.err_delete_failed", { status: res.status }));
            return;
          }
          dlg.close();
          if (state.kanbanStream === stream.id) {
            state.kanbanStream = "all";
          }
          removeKanbanColumnPrefKey(`stream:${stream.id}`);
          await applyStreamMutationSnapshot(data);
          if (state.kanbanEpic !== "all" && !(SNAP.epics || []).some((e) => e.id === state.kanbanEpic)) {
            state.kanbanEpic = "all";
            renderKanban();
          }
          showToast(
            formatStreamDeleteSuccessToast(stream.title, data, {
              card_action: selectedAction,
              cardCount,
              targetStreamTitle,
            }),
            "ok"
          );
        } catch (err) {
          showErr(t("kanban.err_delete_unreachable"));
        } finally {
          if (submitBtn) {
            submitBtn.disabled = false;
            submitBtn.textContent = prevLabel || t("kanban.delete_stream_btn");
          }
        }
      });
    }
  }

  function openDecisionInspector(uid) {
    const d = decisionByUid(uid);
    if (!d) return;
    const badges = [
      `<span class="pill pill-mono">${esc(d.id)}</span>`,
      `<span class="pill pill-mono">${esc(d.epic_id)}</span>`,
      d.standing ? `<span class="pill pill-ready">${esc(t("audit.standing"))}</span>` : "",
      d.date ? `<span class="pill">${esc(d.date)}</span>` : "",
    ];
    const metaCells = [
      `<div><div class="meta-cell-label">${esc(t("inspector.meta_file"))}</div><div class="meta-cell-val"><code>${esc(d.rel_path)}</code></div></div>`,
      d.supersedes.length ? `<div><div class="meta-cell-label">${esc(t("audit.supersedes"))}</div><div class="meta-cell-val">${d.supersedes.map(esc).join(", ")}</div></div>` : "",
      d.cited_by.length
        ? `<div><div class="meta-cell-label">${esc(t("audit.cited_by"))}</div><div class="meta-cell-val">${d.cited_by.map((c) => `<button type="button" class="btn btn-sm" data-open-item="${esc(c)}">${esc(c)}</button>`).join(" ")}</div></div>`
        : "",
    ].filter(Boolean);
    openInspector({
      title: d.title,
      badgesHtml: badges.join(""),
      bodyHtml: `<div class="meta-grid">${metaCells.join("")}</div><div class="md-body">${renderMarkdown(d.markdown, d)}</div>`,
    });
  }

  function isMultiRepoMode() {
    return Boolean(RUNTIME.is_multi_repo || (Array.isArray(RUNTIME.portfolio) && RUNTIME.portfolio.length > 1));
  }

  function resetRepoFocusState() {
    state.progressMapAutoFollow = true;
    state.dagAutoFollow = true;
    state.epicsAutoFollow = true;
    state.progressMapEpic = null;
    state.dagEpic = null;
    state.selectedEpicId = null;
    state.worktreesData = null;
    state.worktreesRepo = null;
    state.worktreesError = "";
    state.worktreesGcResult = null;
    state.finopsData = null;
    state.finopsRepo = null;
    state.finopsError = "";
    state.finopsShareCardMarkdown = "";
    state.recallQuery = "";
    state.recallEpic = "all";
    state.recallNoDecay = false;
    state.recallData = null;
    state.recallLoading = false;
    state.recallError = "";
    state.recallRepo = null;
    state.wakeTriggersData = null;
    state.wakeTriggersLoading = false;
    state.wakeTriggersError = "";
    state.wakeTriggersRepo = null;
    state.bakeoffsData = null;
    state.bakeoffsLoading = false;
    state.bakeoffsError = "";
    state.bakeoffsRepo = null;
    state.bakeoffSelectedId = "";
    state.autopilotData = null;
    state.autopilotLoading = false;
    state.autopilotError = "";
    state.autopilotRepo = null;
    state.autopilotKillReason = "";
    state.autopilotKillConfirm = false;
    state.autopilotKillSubmitting = false;
    state.roomChannel = "all";
    state.boardReplyEpic = "";
  }

  function navigateToRepo(slug) {
    if (!slug || !_HAS_WINDOW) return;
    resetRepoFocusState();
    const hash = window.location.hash || "";
    window.location.assign(`/?repo=${encodeURIComponent(slug)}${hash}`);
  }

  function syncPortfolioHeader() {
    if (!_HAS_DOCUMENT) return;
    const wrap = document.getElementById("portfolioControlsWrap");
    const sel = document.getElementById("portfolioRepoSelect");
    const cnt = document.getElementById("portfolioCountBadge");
    if (!wrap || !sel) return;
    if (!isMultiRepoMode()) {
      wrap.hidden = true;
      return;
    }
    const list = Array.isArray(RUNTIME.portfolio) && RUNTIME.portfolio.length
      ? RUNTIME.portfolio
      : [{ repo_id: getActiveRepoId(), repo_name: (SNAP.meta && SNAP.meta.repo_name) || getActiveRepoId(), writable: RUNTIME.writable }];
    const activeId = getActiveRepoId();
    sel.innerHTML = list
      .map((r) => {
        const rid = String(r.repo_id || "");
        const rname = String(r.repo_name || rid);
        const roTag = r.forced_readonly ? ` [${t("portfolio.forced_ro_tag")}]` : r.writable ? "" : ` [${t("portfolio.ro_tag")}]`;
        return `<option value="${esc(rid)}" ${rid === activeId ? "selected" : ""}>${esc(rname)}${esc(roTag)}</option>`;
      })
      .join("");
    if (cnt) cnt.textContent = String(list.length);
    wrap.hidden = false;
    if (!sel.dataset.boundPortfolio) {
      sel.dataset.boundPortfolio = "1";
      sel.addEventListener("change", () => {
        if (sel.value && sel.value !== getActiveRepoId()) {
          navigateToRepo(sel.value);
        }
      });
    }
    const drawerBtn = document.getElementById("portfolioDrawerBtn");
    if (drawerBtn && !drawerBtn.dataset.boundPortfolioBtn) {
      drawerBtn.dataset.boundPortfolioBtn = "1";
      drawerBtn.addEventListener("click", () => openPortfolioDrawer());
    }
  }

  async function openPortfolioDrawer() {
    if (!_HAS_DOCUMENT) return;
    const dlg = document.getElementById("portfolioDialog");
    const badgesEl = document.getElementById("portfolioDialogBadges");
    const bodyEl = document.getElementById("portfolioDialogBody");
    if (!dlg || !bodyEl) return;

    const renderPortfolioList = (repos, activeId, fromLive) => {
      if (badgesEl) {
        badgesEl.innerHTML = [
          `<span class="pill pill-mono">${esc(t("portfolio.repos_count", { count: repos.length }))}</span>`,
          fromLive ? `<span class="pill pill-live">${esc(t("portfolio.live_badge"))}</span>` : `<span class="pill">${esc(t("portfolio.cached_badge"))}</span>`,
        ].join("");
      }
      if (!repos.length) {
        bodyEl.innerHTML = `<div class="empty-state">${esc(t("portfolio.empty"))}</div>`;
        return;
      }
      bodyEl.innerHTML = `<div class="portfolio-grid">
        ${repos
          .map((r) => {
            const rid = String(r.repo_id || "");
            const isCurrent = rid === activeId;
            const forcedRo = Boolean(r.forced_readonly);
            const writable = Boolean(r.writable) && !forcedRo;
            const trustSt = String(r.trust_status || (forcedRo ? "untrusted" : "verified"));
            const warnings = Array.isArray(r.trust_warnings) ? r.trust_warnings : [];
            const sentinels = Array.isArray(r.sentinels) ? r.sentinels : [];
            const swarms = Number(r.active_swarms || 0);
            const bugs = Number(r.open_bugs || 0);
            const unread = Number(r.unread_attention || 0);
            const modePill = forcedRo
              ? `<span class="pill pill-danger">${esc(t("trust.forced_readonly"))}</span>`
              : writable
              ? `<span class="pill pill-writable">${esc(t("portfolio.writable"))}</span>`
              : `<span class="pill">${esc(t("portfolio.readonly"))}</span>`;
            const trustLabel = trustSt === "verified" ? t("trust.trusted") : trustSt === "untrusted" ? t("trust.untrusted") : trustSt;
            const trustPill = trustSt === "ok" || trustSt === "verified"
              ? `<span class="pill pill-ready">${esc(t("portfolio.trust_prefix", { status: trustLabel }))}</span>`
              : `<span class="pill pill-held">${esc(t("portfolio.trust_prefix", { status: trustLabel }))}</span>`;
            const sentinelSummary = sentinels.length
              ? sentinels
                  .map((s) => `<span class="pill pill-sentinel-${esc(String(s.status || "pending").toLowerCase())}">${esc(s.slug)}: ${esc(s.status || "PENDING")}</span>`)
                  .join(" ")
              : "";
            return `<div class="portfolio-repo-card ${isCurrent ? "is-active" : ""} ${forcedRo ? "is-forced-readonly" : ""}">
              <div class="portfolio-repo-head">
                <div style="min-width:0">
                  <div style="font-weight:700;font-size:14px">${esc(r.repo_name || rid)}</div>
                  <div style="font-size:11.5px;color:var(--text-muted)"><code>${esc(rid)}</code></div>
                </div>
                <div style="display:flex;gap:4px;flex-wrap:wrap;justify-content:flex-end">
                  ${isCurrent ? `<span class="pill pill-ready">${esc(t("status.active"))}</span>` : ""}
                  ${modePill}
                </div>
              </div>
              <div class="portfolio-repo-stats">
                <span class="pill ${swarms > 0 ? "pill-claimed" : ""}">${esc(t("portfolio.active_swarms", { count: swarms }))}</span>
                <span class="pill ${bugs > 0 ? "pill-bug" : ""}">${esc(t("portfolio.open_bugs", { count: bugs }))}</span>
                <span class="pill ${unread > 0 ? "pill-held" : ""}">${esc(t("portfolio.unread_attention", { count: unread }))}</span>
                ${trustPill}
              </div>
              ${sentinelSummary ? `<div style="display:flex;gap:4px;flex-wrap:wrap">${sentinelSummary}</div>` : ""}
              ${warnings.length ? `<div style="font-size:11.5px;color:var(--danger)">${warnings.map((w) => esc(w)).join(" · ")}</div>` : ""}
              <div style="display:flex;justify-content:flex-end;margin-top:auto">
                ${
                  isCurrent
                    ? `<span class="pill pill-mono">${esc(t("portfolio.viewing_now"))}</span>`
                    : `<button type="button" class="btn btn-sm btn-primary" data-switch-portfolio-repo="${esc(rid)}">${esc(t("portfolio.switch_repo"))}</button>`
                }
              </div>
            </div>`;
          })
          .join("")}
      </div>`;
      bodyEl.querySelectorAll("[data-switch-portfolio-repo]").forEach((btn) => {
        btn.addEventListener("click", () => {
          navigateToRepo(btn.dataset.switchPortfolioRepo);
        });
      });
    };

    const initialList = Array.isArray(RUNTIME.portfolio) ? RUNTIME.portfolio : [];
    renderPortfolioList(initialList, getActiveRepoId(), false);
    if (typeof dlg.showModal === "function") {
      if (!dlg.open) dlg.showModal();
    } else {
      dlg.setAttribute("open", "");
    }

    if (RUNTIME.portfolio_api) {
      try {
        const res = await fetch(RUNTIME.portfolio_api, { cache: "no-store" });
        const data = await res.json();
        if (res.ok && data && Array.isArray(data.repos)) {
          renderPortfolioList(data.repos, getActiveRepoId(), true);
        }
      } catch (e) {}
    }
  }

  // --- Header & Tab Switching ---
  function updateHeader() {
    const m = SNAP.meta || {};
    const c = m.counts || {};
    document.getElementById("repoTitle").textContent = m.repo_name || m.repo_id || t("topbar.brand_title");
    const isForcedRo = Boolean(RUNTIME.untrusted_forced_readonly || m.untrusted_forced_readonly);
    const metaBits = [
      `<span>${esc(t("topbar.meta_repo"))} <code>${esc(m.repo_id || "")}</code></span>`,
      m.eos_version ? `<span class="pill pill-mono">EOS v${esc(m.eos_version)}</span>` : "",
      `<span>${esc(t("topbar.meta_generated"))} ${esc(m.generated_at || "")}</span>`,
      `<span class="pill pill-mono">#${esc(m.snapshot_hash || "")}</span>`,
    ].filter(Boolean);
    const boardCtrl = (SNAP.board && SNAP.board.control) || {};
    if (boardCtrl.paused) {
      metaBits.push(`<span class="pill pill-danger">${esc(t("topbar.metaswarm_paused"))}</span>`);
    }
    if (isForcedRo) {
      metaBits.push(`<span class="pill pill-danger">${esc(t("topbar.untrusted_forced_ro"))}</span>`);
    } else if (LIVE_API) {
      metaBits.push(
        RUNTIME.writable
          ? `<span class="pill pill-writable">${esc(t("topbar.control_plane_active"))}</span>`
          : `<span class="pill pill-live">${esc(t("topbar.live_readonly_server"))}</span>`
      );
    }
    if (LIVE_API) {
      document.getElementById("refreshBtn").hidden = false;
      const arWrap = document.getElementById("autoRefreshWrap");
      const arChk = document.getElementById("autoRefreshChk");
      if (arWrap) arWrap.hidden = false;
      if (arChk) arChk.checked = Boolean(state.autoRefresh);
    }
    const settingsBtn = document.getElementById("settingsBtn");
    if (settingsBtn) settingsBtn.hidden = false;
    document.getElementById("quickAddBtn").hidden = !RUNTIME.writable;
    const recallBtn = document.getElementById("recallToggleBtn");
    if (recallBtn) recallBtn.hidden = !RUNTIME.recall_api;
    if (m.exclude_private && m.private_streams_omitted > 0) {
      metaBits.push(`<span class="pill pill-private">${esc(t("topbar.private_streams_omitted", { count: m.private_streams_omitted }))}</span>`);
    }
    document.getElementById("repoMeta").innerHTML = metaBits.join(" ");

    document.getElementById("count-kanban").textContent = String(c.items || 0);
    document.getElementById("count-epics").textContent = String(c.epics || 0);
    const dagNodesCount = SNAP.dag && Array.isArray(SNAP.dag.nodes) ? SNAP.dag.nodes.length : 0;
    const kgNodesCount = typeof c.knowledge_nodes === "number"
      ? c.knowledge_nodes
      : (SNAP.knowledge && Array.isArray(SNAP.knowledge.nodes) ? SNAP.knowledge.nodes.length : 0);
    const graphsCountEl = document.getElementById("count-graphs");
    if (graphsCountEl) graphsCountEl.textContent = String(dagNodesCount + kgNodesCount);
    syncReasoningTab();
    document.getElementById("count-audit").textContent = String(
      (c.decisions || 0) + (c.stale_evidence || 0) + (c.awaiting_owner || 0) + (c.owner_inbox_pending || 0)
    );
    const chronCountEl = document.getElementById("count-chronology");
    if (chronCountEl) {
      const chronTotal = typeof c.chronology === "number"
        ? c.chronology
        : typeof SNAP.chronology_count === "number"
        ? SNAP.chronology_count
        : Array.isArray(SNAP.chronology_static)
        ? SNAP.chronology_static.length
        : 0;
      chronCountEl.textContent = String(chronTotal);
    }
    syncPortfolioHeader();
    syncAlertsToggleButton();
    syncBoardTab();
    syncFinopsTab();
    if (typeof syncAutopilotControlPill === "function") syncAutopilotControlPill();
    if (typeof syncPopoutIndicators === "function") syncPopoutIndicators();
  }

  function hasBoardTab() {
    const b = SNAP.board || {};
    const pres = Array.isArray(b.presence) ? b.presence : [];
    const comp = Array.isArray(b.recently_completed) ? b.recently_completed : [];
    const msgs = Array.isArray(b.messages) ? b.messages : [];
    const res = Array.isArray(b.reservations) ? b.reservations : [];
    const arcs = Array.isArray(b.archives) ? b.archives : [];
    const paused = Boolean(b.control && b.control.paused);
    const hasSentinels = Array.isArray(SNAP.sentinels) && SNAP.sentinels.length > 0;
    const hasOrch = Boolean(SNAP.orchestrator && SNAP.orchestrator.enabled);
    const hasCommunity = Boolean(SNAP.community && SNAP.community.applications_enabled);
    return Boolean((b.active_count || 0) > 0 || pres.length > 0 || comp.length > 0 || msgs.length > 0 || res.length > 0 || arcs.length > 0 || paused || hasSentinels || hasOrch || hasCommunity || RUNTIME.board_post_api);
  }

  function setTab(tabName, updateHash) {
    let rawTab = String(tabName || "overview").trim();
    const enabledMods = getEnabledModules();
    if (rawTab === "dag") {
      state.graphsMode = "dag";
      rawTab = "graphs";
    } else if (rawTab === "knowledge") {
      state.graphsMode = "knowledge";
      rawTab = "graphs";
    } else if (rawTab === "reasoning") {
      if (enabledMods.includes("theory") || SNAP.reasoning) {
        state.activeModule = "theory";
        rawTab = "module";
      } else {
        rawTab = "overview";
      }
    } else if (rawTab.startsWith("module:") || rawTab.startsWith("mod-")) {
      const mName = (rawTab.startsWith("module:") ? rawTab.slice("module:".length) : rawTab.slice("mod-".length)).trim();
      if (enabledMods.includes(mName)) {
        state.activeModule = mName;
        rawTab = "module";
      } else {
        rawTab = "overview";
      }
    }

    const valid = ["overview", "kanban", "epics", "graphs", "audit", "chronology", "finops"];
    if (enabledMods.length > 0) valid.push("module");
    if (hasBoardTab()) valid.push("board");
    if (!valid.includes(rawTab)) rawTab = "overview";
    if (rawTab === "module" && (!state.activeModule || !enabledMods.includes(state.activeModule))) {
      state.activeModule = enabledMods[0] || null;
      if (!state.activeModule) rawTab = "overview";
    }

    const prevTab = state.tab;
    if (prevTab === "graphs" && rawTab !== "graphs") {
      stopDagRuntime();
    }
    state.tab = rawTab;
    let activeBtn = null;
    document.querySelectorAll(".tab-btn").forEach((btn) => {
      const isSelected = btn.dataset.tab === rawTab;
      btn.setAttribute("aria-selected", String(isSelected));
      if (isSelected) activeBtn = btn;
    });
    if (activeBtn && typeof activeBtn.scrollIntoView === "function") {
      try {
        activeBtn.scrollIntoView({ block: "nearest", inline: "nearest", container: "nearest" });
      } catch (e) {
        activeBtn.scrollIntoView({ block: "nearest", inline: "nearest" });
      }
    }
    document.querySelectorAll(".tab-panel").forEach((panel) => {
      panel.classList.toggle("active", panel.id === `panel-${rawTab}`);
    });
    syncModulesMenu();
    const targetHash = rawTab === "module" && state.activeModule ? `#module:${state.activeModule}` : `#${rawTab}`;
    if (updateHash !== false && window.location.hash !== targetHash) {
      history.replaceState(null, "", targetHash);
    }
    renderActiveTab();
    if (typeof syncPopoutIndicators === "function") syncPopoutIndicators();
    if (prevTab !== rawTab && _HAS_WINDOW && typeof window.scrollTo === "function") {
      try {
        window.scrollTo(0, 0);
      } catch (_err) {}
    }
  }

  function saveCollapsedPanes() {
    try {
      localStorage.setItem("eos_collapsed_panes", JSON.stringify(state.collapsedPanes || {}));
    } catch (e) {}
  }

  function getActiveTabCollapsibleContainers(panelEl) {
    if (!panelEl) return [];
    const results = [];
    const seen = new Set();
    const register = (container, headerEl, key) => {
      if (!container || !headerEl || seen.has(container)) return;
      seen.add(container);
      results.push({ container, headerEl, key });
    };

    // 1. Kanban columns
    panelEl.querySelectorAll(".kanban-col[data-kcol-key]").forEach((col) => {
      const hdr = col.querySelector(":scope > .kanban-col-header");
      const k = col.dataset.collapseKey || `kanban:col:${col.dataset.kcolKey}`;
      register(col, hdr, k);
    });

    // 2. Epics sidebar
    panelEl.querySelectorAll(".epic-sidebar").forEach((sb) => {
      const hdr = sb.querySelector(":scope > .epic-sidebar-head");
      const k = sb.dataset.collapseKey || "epics:sidebar";
      register(sb, hdr, k);
    });

    // 3. Chronology day groups
    panelEl.querySelectorAll(".chronology-day-group").forEach((grp, idx) => {
      const hdr = grp.querySelector(":scope > .chronology-day-head");
      const k = grp.dataset.collapseKey || `chronology:day:${idx}`;
      register(grp, hdr, k);
    });

    // 4. Standard panels with a header bar or section-heading
    panelEl.querySelectorAll(".panel").forEach((panel, idx) => {
      if (panel.classList.contains("empty-state")) return;
      const hdr =
        panel.querySelector(":scope > .pane-header-bar") ||
        panel.querySelector(":scope > .section-heading");
      if (!hdr) return;
      let k = panel.dataset.collapseKey;
      if (!k) {
        const headingNode = hdr.classList.contains("section-heading")
          ? hdr
          : hdr.querySelector(".section-heading") || hdr;
        const rawTxt = String(headingNode.textContent || "")
          .replace(/\s+/g, " ")
          .replace(/\d+/g, "")
          .trim()
          .toLowerCase()
          .slice(0, 48);
        k = `${state.tab}:panel:${rawTxt || idx}`;
      }
      register(panel, hdr, k);
    });

    return results;
  }

  function updateCollapseAllButton() {
    const btn = document.getElementById("tabCollapseAllBtn");
    if (!btn) return;
    const panelEl = document.getElementById(`panel-${state.tab}`);
    const items = getActiveTabCollapsibleContainers(panelEl);
    if (!items.length) {
      btn.hidden = true;
      return;
    }
    btn.hidden = false;
    const allCollapsed = items.every((it) => it.container.classList.contains("is-collapsed-pane"));
    btn.textContent = allCollapsed ? t("tabs.expand_all") : t("tabs.collapse_all");
    btn.setAttribute("aria-pressed", allCollapsed ? "true" : "false");
    btn.title = allCollapsed
      ? t("tabs.expand_all_title")
      : t("tabs.collapse_all_btn_title");
  }

  function applyCollapsiblePanes(panelEl) {
    if (!panelEl) {
      updateCollapseAllButton();
      return;
    }
    const items = getActiveTabCollapsibleContainers(panelEl);
    items.forEach(({ container, headerEl, key }) => {
      container.dataset.collapseKey = key;
      const isCollapsed = Boolean(state.collapsedPanes && state.collapsedPanes[key]);
      container.classList.toggle("is-collapsed-pane", isCollapsed);

      let toggleBtn = headerEl.querySelector(":scope > .pane-collapse-btn, :scope > .pane-collapse-tail > .pane-collapse-btn");
      if (!toggleBtn) {
        // Wrap bare leading text nodes inside .section-heading in a <span> so margin-right:auto aligns title left and pill+chevron right
        if (headerEl.classList.contains("section-heading") && headerEl.firstChild && headerEl.firstChild.nodeType === 3 && headerEl.firstChild.textContent.trim()) {
          const titleSpan = document.createElement("span");
          titleSpan.textContent = headerEl.firstChild.textContent.trim();
          headerEl.replaceChild(titleSpan, headerEl.firstChild);
        }
        toggleBtn = document.createElement("button");
        toggleBtn.type = "button";
        toggleBtn.className = "pane-collapse-btn";
        toggleBtn.innerHTML = '<svg viewBox="0 0 16 16" fill="currentColor" aria-hidden="true"><path d="M3.2 5.5a.75.75 0 0 1 1.06 0L8 9.24l3.74-3.74a.75.75 0 1 1 1.06 1.06l-4.27 4.27a.75.75 0 0 1-1.06 0L3.2 6.56a.75.75 0 0 1 0-1.06Z"/></svg>';
        headerEl.appendChild(toggleBtn);
      }
      toggleBtn.setAttribute("aria-expanded", isCollapsed ? "false" : "true");
      toggleBtn.setAttribute("aria-label", isCollapsed ? t("tabs.expand_section") : t("tabs.collapse_section"));
      toggleBtn.title = isCollapsed ? t("tabs.expand_section") : t("tabs.collapse_section");

      if (!toggleBtn.dataset.collapseBound) {
        toggleBtn.dataset.collapseBound = "1";
        toggleBtn.addEventListener("click", (ev) => {
          ev.preventDefault();
          ev.stopPropagation();
          const curKey = container.dataset.collapseKey;
          const nextCollapsed = !container.classList.contains("is-collapsed-pane");
          container.classList.toggle("is-collapsed-pane", nextCollapsed);
          if (!state.collapsedPanes) state.collapsedPanes = {};
          if (nextCollapsed) state.collapsedPanes[curKey] = true;
          else delete state.collapsedPanes[curKey];
          saveCollapsedPanes();
          toggleBtn.setAttribute("aria-expanded", nextCollapsed ? "false" : "true");
          toggleBtn.setAttribute("aria-label", nextCollapsed ? t("tabs.expand_section") : t("tabs.collapse_section"));
          toggleBtn.title = nextCollapsed ? t("tabs.expand_section") : t("tabs.collapse_section");
          updateCollapseAllButton();
        });
      }
    });
    updateCollapseAllButton();
  }

  function renderActiveTab() {
    updateGlobalTrustAlertBanner();
    if (state.tab === "overview") renderOverview();
    else if (state.tab === "kanban") renderKanban();
    else if (state.tab === "epics") renderEpics();
    else if (state.tab === "graphs") renderGraphs();
    else if (state.tab === "audit") renderAudit();
    else if (state.tab === "chronology") renderChronology();
    else if (state.tab === "finops") renderFinops();
    else if (state.tab === "module") renderModulePanel(state.activeModule);
    else if (state.tab === "board" && hasBoardTab()) renderBoard();
    applyCollapsiblePanes(document.getElementById(`panel-${state.tab}`));
  }

  function renderGraphs() {
    const el = document.getElementById("panel-graphs");
    if (!el) return;
    const mode = state.graphsMode === "knowledge" ? "knowledge" : "dag";
    const dagCount = (SNAP.dag && Array.isArray(SNAP.dag.nodes)) ? SNAP.dag.nodes.length : 0;
    const kgCount = (SNAP.knowledge && Array.isArray(SNAP.knowledge.nodes)) ? SNAP.knowledge.nodes.length : 0;
    el.innerHTML = `
      <div class="graphs-subbar">
        <div class="segmented" role="group" aria-label="${esc(t("graphs.mode_aria"))}">
          <button type="button" data-graphs-mode="dag" aria-pressed="${mode === "dag"}">${esc(t("graphs.dependency_dag"))} (${dagCount})</button>
          <button type="button" data-graphs-mode="knowledge" aria-pressed="${mode === "knowledge"}">${esc(t("graphs.knowledge_graph"))} (${kgCount})</button>
        </div>
        <span style="font-size:12px;color:var(--text-secondary)">
          ${esc(mode === "dag" ? t("graphs.dag_subtitle") : t("graphs.kg_subtitle"))}
        </span>
      </div>
      <div id="graphsContentHost"></div>
    `;
    el.querySelectorAll("[data-graphs-mode]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const nextMode = btn.dataset.graphsMode;
        if (nextMode !== state.graphsMode) {
          stopDagRuntime();
          state.graphsMode = nextMode;
          renderGraphs();
        }
      });
    });
    const host = document.getElementById("graphsContentHost");
    if (mode === "knowledge") {
      stopDagRuntime();
      renderKnowledge(host);
    } else {
      renderDag(host);
    }
  }

  // --- Optional Reasoning tab (only when the snapshot carries a "reasoning" section: theory module enabled) ---
  const REASON_COLORS = {
    supersedes: "#9333ea",
    supports: "#16a34a",
    derives_from: "#16a34a",
    refutes: "#dc2626",
    contradicts: "#ea580c",
  };
  const REASON_DASH = { derives_from: ' stroke-dasharray="5 3"', contradicts: ' stroke-dasharray="2 3"' };
  const REASON_STATE_PILL = {
    refuted: "pill-danger",
    superseded: "pill-moved",
    contested: "pill-deferred",
    undermined: "pill-attention",
    stale_premise: "pill-deferred",
    live: "pill-ready",
  };

  const MODULE_LABEL_KEYS = {
    theory: "modules.theory",
    lean: "modules.lean",
    experiments: "modules.experiments",
    releases: "modules.releases",
    ops: "modules.ops",
    github_bridge: "modules.github_bridge",
    trackers: "modules.trackers",
    autopilot: "modules.autopilot",
  };

  function formatModuleLabel(modName) {
    const key = String(modName || "").trim();
    if (MODULE_LABEL_KEYS[key]) return t(MODULE_LABEL_KEYS[key]);
    return key ? key.charAt(0).toUpperCase() + key.slice(1) : t("modules.default_label");
  }

  function getEnabledModules() {
    const metaMods = (SNAP && SNAP.meta && Array.isArray(SNAP.meta.enabled_modules)) ? SNAP.meta.enabled_modules : [];
    const dataMods = (SNAP && SNAP.modules && typeof SNAP.modules === "object") ? Object.keys(SNAP.modules) : [];
    const seen = new Set();
    const out = [];
    const add = (m) => {
      const k = String(m || "").trim();
      if (k && !seen.has(k)) {
        seen.add(k);
        out.push(k);
      }
    };
    metaMods.forEach(add);
    dataMods.forEach(add);
    if (SNAP && SNAP.reasoning) add("theory");
    if (RUNTIME && RUNTIME.autopilot_status_api) add("autopilot");
    return out;
  }

  function syncModulesMenu() {
    if (!_HAS_DOCUMENT) return;
    const mods = getEnabledModules();
    const existingWrap = document.getElementById("modulesMenuWrap");
    const existingPanel = document.getElementById("panel-module");
    if (!mods.length) {
      if (existingWrap) existingWrap.remove();
      if (existingPanel) existingPanel.remove();
      return;
    }

    let wrap = existingWrap;
    if (!wrap) {
      const tabsBar = document.querySelector(".tabs-bar");
      const collapseBtn = document.getElementById("tabCollapseAllBtn");
      if (!tabsBar) return;
      wrap = document.createElement("div");
      wrap.id = "modulesMenuWrap";
      wrap.className = "modules-menu-wrap";
      wrap.innerHTML = `
        <button type="button" id="modulesMenuBtn" class="btn btn-sm btn-quiet modules-menu-btn" aria-haspopup="menu" aria-expanded="false" aria-controls="modulesDropdown"></button>
        <div id="modulesDropdown" class="modules-dropdown" role="menu" aria-label="${esc(t("modules.menu_aria"))}" hidden></div>
      `;
      if (collapseBtn && collapseBtn.parentNode === tabsBar) {
        tabsBar.insertBefore(wrap, collapseBtn);
      } else {
        tabsBar.appendChild(wrap);
      }
      const btn = wrap.querySelector("#modulesMenuBtn");
      const menu = wrap.querySelector("#modulesDropdown");
      btn.addEventListener("click", (ev) => {
        ev.stopPropagation();
        const willOpen = menu.hidden;
        menu.hidden = !willOpen;
        btn.setAttribute("aria-expanded", String(willOpen));
      });
      if (!document.body.dataset.boundModulesOutsideClick) {
        document.body.dataset.boundModulesOutsideClick = "1";
        document.addEventListener("click", (ev) => {
          const w = document.getElementById("modulesMenuWrap");
          const m = document.getElementById("modulesDropdown");
          const b = document.getElementById("modulesMenuBtn");
          if (w && m && !m.hidden && !w.contains(ev.target)) {
            m.hidden = true;
            if (b) b.setAttribute("aria-expanded", "false");
          }
        });
        document.addEventListener("keydown", (ev) => {
          const m = document.getElementById("modulesDropdown");
          const b = document.getElementById("modulesMenuBtn");
          if (ev.key === "Escape" && m && !m.hidden) {
            m.hidden = true;
            if (b) b.setAttribute("aria-expanded", "false");
          }
        });
      }
    }

    let panel = existingPanel;
    if (!panel) {
      const mainEl = document.querySelector("main.main");
      if (mainEl) {
        panel = document.createElement("section");
        panel.id = "panel-module";
        panel.className = state.tab === "module" ? "tab-panel active" : "tab-panel";
        panel.setAttribute("role", "tabpanel");
        panel.setAttribute("aria-labelledby", "modulesMenuBtn");
        mainEl.appendChild(panel);
      }
    }

    const btn = document.getElementById("modulesMenuBtn");
    const menu = document.getElementById("modulesDropdown");
    const isModActive = state.tab === "module" && state.activeModule && mods.includes(state.activeModule);
    if (btn) {
      btn.classList.toggle("is-active", Boolean(isModActive));
      btn.innerHTML = isModActive
        ? esc(t("modules.active_btn_prefix", { label: formatModuleLabel(state.activeModule) }))
        : `${esc(t("tabs.modules"))} <span class="tab-count">${mods.length}</span>`;
    }
    if (menu) {
      menu.innerHTML = mods
        .map((m) => {
          const cur = isModActive && state.activeModule === m;
          const badge = m === "theory" && SNAP.reasoning && SNAP.reasoning.counts
            ? t("modules.links_count", { count: SNAP.reasoning.counts.links || 0 })
            : "";
          return `<button type="button" class="export-menu-item modules-menu-item" role="menuitem" data-open-module="${esc(m)}" aria-current="${cur ? "true" : "false"}">
            <span>${esc(formatModuleLabel(m))}</span>
            ${badge ? `<span class="pill pill-mono">${esc(badge)}</span>` : ""}
          </button>`;
        })
        .join("");
      menu.querySelectorAll("[data-open-module]").forEach((itemBtn) => {
        itemBtn.addEventListener("click", () => {
          const chosen = itemBtn.dataset.openModule;
          menu.hidden = true;
          if (btn) btn.setAttribute("aria-expanded", "false");
          state.activeModule = chosen;
          setTab("module");
        });
      });
    }
  }

  function syncReasoningTab() {
    syncModulesMenu();
  }

  function renderModulePanel(modName) {
    const el = document.getElementById("panel-module");
    if (!el) return;
    const mods = getEnabledModules();
    const mod = modName && mods.includes(modName) ? modName : mods[0];
    if (!mod) {
      el.innerHTML = `<div class="empty-state">${esc(t("modules.none_enabled"))}</div>`;
      return;
    }
    state.activeModule = mod;

    if (_HAS_WINDOW && typeof window.__EOS_RENDER_MODULE__ === "function") {
      try {
        const handled = window.__EOS_RENDER_MODULE__(mod, el, SNAP, {
          esc,
          openItemInspector,
          openDecisionInspector,
          setTab,
          renderReasoning,
        });
        if (handled) {
          applyCollapsiblePanes(el);
          return;
        }
      } catch (err) {
        el.innerHTML = `<div class="panel" style="border-color:var(--danger)"><strong>${esc(t("modules.renderer_error", { module: mod }))}</strong><div style="font-size:12.5px;margin-top:4px">${esc(err && err.message ? err.message : String(err))}</div></div>`;
        return;
      }
    }

    if (mod === "theory" && SNAP.reasoning) {
      renderReasoning(el);
      return;
    }

    const modData = (SNAP.modules && SNAP.modules[mod]) || null;
    const modSelectorHtml = mods.length > 1
      ? `<div class="segmented" role="group" aria-label="${esc(t("modules.switch_aria"))}">
          ${mods.map((m) => `<button type="button" data-switch-mod="${esc(m)}" aria-pressed="${m === mod}">${esc(formatModuleLabel(m))}</button>`).join("")}
        </div>`
      : "";

    let bodyHtml = "";
    if (!modData || typeof modData !== "object") {
      bodyHtml = `<div class="panel"><div class="empty-state">${esc(t("modules.no_payload", { module: mod }))}</div></div>`;
    } else {
      const scalarEntries = [];
      const complexEntries = [];
      Object.entries(modData).forEach(([k, v]) => {
        if (v === null || typeof v === "string" || typeof v === "number" || typeof v === "boolean") {
          scalarEntries.push([k, v]);
        } else {
          complexEntries.push([k, v]);
        }
      });
      const kvHtml = scalarEntries.length
        ? `<div class="module-kv-grid">
            ${scalarEntries
              .map(
                ([k, v]) => `<div class="kpi-card" style="cursor:default">
                  <div class="kpi-label">${esc(k.replace(/_/g, " "))}</div>
                  <div class="kpi-value" style="font-size:18px">${esc(String(v))}</div>
                </div>`
              )
              .join("")}
          </div>`
        : "";
      const sectionsHtml = complexEntries
        .map(
          ([k, v]) => `<div class="panel" style="margin-bottom:12px" data-collapse-key="module:${esc(mod)}:${esc(k)}">
            <h3 class="section-heading"><span>${esc(k.replace(/_/g, " "))}</span><span class="pill pill-mono">${Array.isArray(v) ? esc(t("modules.items_count", { count: v.length })) : esc(t("modules.object_type"))}</span></h3>
            <pre class="module-json-pre"><code>${esc(JSON.stringify(v, null, 2))}</code></pre>
          </div>`
        )
        .join("");
      bodyHtml = `${kvHtml}${sectionsHtml || `<div class="panel"><div class="empty-state">${esc(t("modules.no_detailed_items"))}</div></div>`}`;
    }

    el.innerHTML = `
      <div class="toolbar">
        <div class="toolbar-group">
          <strong style="font-size:15px">${esc(formatModuleLabel(mod))}</strong>
          <span class="pill pill-mono">module:${esc(mod)}</span>
        </div>
        ${modSelectorHtml}
      </div>
      ${bodyHtml}
    `;
    el.querySelectorAll("[data-switch-mod]").forEach((b) => {
      b.addEventListener("click", () => {
        state.activeModule = b.dataset.switchMod;
        setTab("module");
      });
    });
  }

  // =========================================================================
  // S1-03: Overview 3-Mode Live Visual Progress Map & Declarative Modules
  // =========================================================================

  function fnv1a32(str) {
    let h = 2166136261;
    const s = String(str || "");
    for (let i = 0; i < s.length; i += 1) {
      h ^= s.charCodeAt(i);
      h = Math.imul(h, 16777619) >>> 0;
    }
    return h >>> 0;
  }

  function _normalizeAgentHandle(raw) {
    const clean = String(raw == null ? "" : raw).trim().replace(/^[.,;:()\[\]]+|[.,;:()\[\]]+$/g, "");
    if (!clean) return "";
    const low = clean.toLowerCase();
    if (low === "none" || low === "null" || low === "unassigned" || low === "~") return "";
    return clean;
  }

  function resolveNodeDisplayAgent(node, item) {
    const n = node && typeof node === "object" ? node : {};
    const it = item && typeof item === "object" ? item : {};
    const statusRaw = String(n.status || it.status || "").toLowerCase();
    const isDoneLike = statusRaw === "done" || statusRaw === "moved" || statusRaw === "dropped";
    const activeClaim = !isDoneLike || Boolean(n.claimed || it.claimed);
    const activeAgent = _normalizeAgentHandle(
      (activeClaim ? (it.claimed_by || n.claimed_by) : "") ||
      it.agent ||
      n.agent
    );
    if (activeAgent) return activeAgent;
    const completedBy = _normalizeAgentHandle(it.completed_by || n.completed_by);
    if (completedBy) return completedBy;
    const precomputed = _normalizeAgentHandle(it.display_agent || n.display_agent || n.actor || it.actor);
    if (precomputed) return precomputed;
    const owner = _normalizeAgentHandle(it.owner || n.owner);
    if (owner) return owner;
    return _normalizeAgentHandle(it.claimed_by || n.claimed_by);
  }

  function isActorColorMode(colorMode) {
    const m = String(colorMode || "").trim().toLowerCase();
    return m === "actor" || m === "agent";
  }

  function getActorColorIndex(actorName) {
    const clean = _normalizeAgentHandle(actorName);
    if (!clean) return -1;
    return fnv1a32(clean) % 8;
  }

  function getActorColorVar(actorName) {
    const idx = getActorColorIndex(actorName);
    return idx >= 0 ? `var(--actor-${idx})` : "var(--text-muted)";
  }

  function validateEmbedHttpsUrl(rawUrl) {
    const raw = String(rawUrl == null ? "" : rawUrl).trim();
    if (!raw) return { empty: true, valid: true, url: "", error: "" };
    if (raw.length > 2048 || /[\x00-\x1f\x7f]/.test(raw)) {
      return { empty: false, valid: false, url: "", error: t("progress_map.err_url_length") };
    }
    try {
      const parsed = new URL(raw);
      if (parsed.protocol !== "https:") {
        return { empty: false, valid: false, url: "", error: t("progress_map.err_url_https") };
      }
      if (!parsed.hostname) {
        return { empty: false, valid: false, url: "", error: t("progress_map.err_url_host") };
      }
      if (parsed.username || parsed.password) {
        return { empty: false, valid: false, url: "", error: t("progress_map.err_url_creds") };
      }
      return { empty: false, valid: true, url: parsed.href, error: "" };
    } catch (_err) {
      return { empty: false, valid: false, url: "", error: t("progress_map.err_url_invalid") };
    }
  }

  function sanitizeEmbedBaseUrl(rawUrl) {
    const fallback = "https://example.org/eos-public";
    const raw = String(rawUrl == null ? "" : rawUrl).trim().replace(/\/+$/, "");
    if (!raw) return fallback;
    if (/[\x00-\x1f\x7f]/.test(raw) || raw.length > 2048) return fallback;
    if (!/^https?:\/\//i.test(raw)) return fallback;
    try {
      const parsed = new URL(raw);
      if (parsed.protocol !== "http:" && parsed.protocol !== "https:") return fallback;
      if (parsed.username || parsed.password) return fallback;
    } catch (_err) {
      return fallback;
    }
    return raw;
  }

  function parseRealTimestampMs(raw) {
    if (raw == null || raw === "" || typeof raw === "boolean") return null;
    if (typeof raw === "number") {
      return Number.isFinite(raw) && raw > 0 ? raw : null;
    }
    const s = String(raw).trim();
    if (!s) return null;
    const utc = normalizeTsToUtc(s);
    if (utc) {
      const t = Date.parse(utc);
      if (Number.isFinite(t)) return t;
    }
    const direct = Date.parse(s);
    return Number.isFinite(direct) ? direct : null;
  }

  function computeProgressMapTopology(nodes, edges) {
    const byUid = new Map(nodes.map((n) => [n.uid, n]));
    const prereqs = new Map();
    const dependents = new Map();
    nodes.forEach((n) => {
      prereqs.set(n.uid, []);
      dependents.set(n.uid, []);
    });
    edges.forEach((e) => {
      if (!e || (e.rel && e.rel !== "depends_on" && e.rel !== "moved_to")) return;
      if (!byUid.has(e.from) || !byUid.has(e.to) || e.from === e.to) return;
      prereqs.get(e.from).push(e.to);
      dependents.get(e.to).push(e.from);
    });

    const needsDepth = nodes.some((n) => typeof n.depth !== "number" || !Number.isFinite(n.depth));
    if (needsDepth) {
      const indeg = new Map();
      const q = [];
      nodes.forEach((n) => {
        const d = (prereqs.get(n.uid) || []).length;
        indeg.set(n.uid, d);
        if (d === 0) q.push(n.uid);
        if (typeof n.depth !== "number" || !Number.isFinite(n.depth)) n.depth = 0;
      });
      q.sort();
      const order = [];
      while (q.length) {
        const u = q.shift();
        order.push(u);
        (dependents.get(u) || []).forEach((v) => {
          indeg.set(v, (indeg.get(v) || 0) - 1);
          if (indeg.get(v) === 0) q.push(v);
        });
      }
      order.forEach((u) => {
        const ps = prereqs.get(u) || [];
        if (ps.length) {
          const maxP = ps.reduce((mx, p) => Math.max(mx, byUid.get(p).depth || 0), 0);
          byUid.get(u).depth = maxP + 1;
        }
      });

      const hasCrit = nodes.some((n) => Boolean(n.critical_path));
      if (!hasCrit) {
        const openSet = new Set(
          nodes.filter((n) => ["todo", "in_progress", "blocked", "claimed", "ready", "waiting_deps"].includes(n.effective_status || n.status)).map((n) => n.uid)
        );
        const byEpic = new Map();
        order.forEach((u) => {
          if (!openSet.has(u)) return;
          const ep = byUid.get(u).epic_id || "EPIC";
          if (!byEpic.has(ep)) byEpic.set(ep, []);
          byEpic.get(ep).push(u);
        });
        byEpic.forEach((uids) => {
          const epSet = new Set(uids);
          const bestLen = new Map();
          const bestPrev = new Map();
          uids.forEach((u) => {
            const openPs = (prereqs.get(u) || []).filter((p) => epSet.has(p));
            if (!openPs.length) {
              bestLen.set(u, 1);
              bestPrev.set(u, null);
            } else {
              let win = openPs[0];
              openPs.forEach((p) => {
                if ((bestLen.get(p) || 0) > (bestLen.get(win) || 0)) win = p;
              });
              bestLen.set(u, (bestLen.get(win) || 0) + 1);
              bestPrev.set(u, win);
            }
          });
          let endUid = uids[0];
          uids.forEach((u) => {
            if ((bestLen.get(u) || 0) > (bestLen.get(endUid) || 0)) endUid = u;
          });
          if (endUid && ((bestLen.get(endUid) || 0) >= 2 || uids.length === 1)) {
            let cur = endUid;
            while (cur) {
              byUid.get(cur).critical_path = true;
              cur = bestPrev.get(cur);
            }
          }
        });
      }
    }
    return { nodes, edges };
  }

  function buildProgressMapData(snap) {
    const s = snap || SNAP || {};
    const items = Array.isArray(s.items) ? s.items : [];
    const cardItems = items.filter((it) => it && (it.item_kind === "card" || !it.item_kind));
    const itemByUidMap = new Map();
    cardItems.forEach((it) => {
      if (it.uid) itemByUidMap.set(it.uid, it);
    });

    const pm = s.progress_map && Array.isArray(s.progress_map.nodes) && s.progress_map.nodes.length ? s.progress_map : null;
    const dag = s.dag && Array.isArray(s.dag.nodes) && s.dag.nodes.length ? s.dag : null;

    const rawNodes = pm ? pm.nodes : (dag ? dag.nodes : cardItems);
    const nodes = [];
    const seenUids = new Set();

    rawNodes.forEach((raw) => {
      if (!raw) return;
      const uid = String(raw.uid || (raw.epic_id && raw.id ? `${raw.epic_id}/${raw.id}` : raw.id || "")).trim();
      if (!uid || seenUids.has(uid)) return;
      seenUids.add(uid);
      const it = itemByUidMap.get(uid) || null;
      const status = String(raw.status || (it && it.status) || "todo").toLowerCase();
      const rawEffStatus = String(raw.effective_status || (it && it.effective_status) || status).toLowerCase();
      const isHold = Boolean(
        raw.hold === true ||
        String(raw.hold || "").toLowerCase() === "true" ||
        (it && (it.hold === true || String(it.hold || "").toLowerCase() === "true"))
      );
      const awaitingVal = String(raw.awaiting || (it && it.awaiting) || "").trim();
      const effectiveStatus = (status !== "done" && status !== "moved" && status !== "dropped" && (isHold || awaitingVal))
        ? "held"
        : rawEffStatus;
      const completedBy = _normalizeAgentHandle(raw.completed_by || (it && it.completed_by));
      const actor = resolveNodeDisplayAgent(raw, it);
      const deps = Array.isArray(raw.depends_on)
        ? raw.depends_on
        : (it && Array.isArray(it.depends_on) ? it.depends_on : []);
      const telemetry = raw.telemetry || (it && it.telemetry) || (s.telemetry && s.telemetry.by_card && s.telemetry.by_card[uid]) || null;

      nodes.push({
        uid,
        id: String(raw.id || (it && it.id) || uid),
        epic_id: String(raw.epic_id || (it && it.epic_id) || "EPIC"),
        epic_num: Number(raw.epic_num != null ? raw.epic_num : (it && it.epic_num != null ? it.epic_num : 0)) || 0,
        epic_title: String(raw.epic_title || (it && it.epic_title) || ""),
        title: String(raw.title || (it && it.title) || raw.id || uid),
        status,
        effective_status: effectiveStatus,
        claimed: Boolean((raw.claimed || (it && it.claimed) || rawEffStatus === "claimed" || status === "in_progress") && !isHold && !awaitingVal),
        hold: isHold,
        hold_reason: String(raw.hold_reason || (it && it.hold_reason) || ""),
        awaiting: awaitingVal,
        claimed_by: String(raw.claimed_by || (it && it.claimed_by) || ""),
        agent: String(raw.agent || (it && it.agent) || ""),
        completed_by: completedBy,
        display_agent: actor,
        owner: String(raw.owner || (it && it.owner) || ""),
        session_tool: String(raw.session_tool || (it && it.session_tool) || ""),
        session_id: String(raw.session_id || (it && it.session_id) || ""),
        claimed_session_id: String(raw.claimed_session_id || (it && it.claimed_session_id) || ""),
        worktree: String(raw.worktree || (it && it.worktree) || ""),
        has_worktree: Boolean(raw.has_worktree || (it && it.has_worktree) || raw.worktree || (it && it.worktree)),
        actor,
        stage: String(raw.stage || (it && it.stage) || ""),
        priority: raw.priority != null ? raw.priority : (it ? it.priority : null),
        is_bug: Boolean(raw.is_bug || (it && it.is_bug)),
        severity: String(raw.severity || (it && it.severity) || ""),
        depth: typeof raw.depth === "number" && Number.isFinite(raw.depth) ? raw.depth : null,
        critical_path: Boolean(raw.critical_path),
        depends_on: deps,
        created_at: raw.created_at || raw.created || (it && (it.created_at || it.created)) || "",
        claimed_at: raw.claimed_at || (it && it.claimed_at) || "",
        started_at: raw.started_at || raw.started || (it && (it.started_at || it.started)) || "",
        updated_at: raw.updated_at || raw.updated || (it && (it.updated_at || it.updated)) || "",
        declared_updated_at: raw.declared_updated_at || (it && it.declared_updated_at) || "",
        completed_at: raw.completed_at || (it && it.completed_at) || "",
        execution_started_at: raw.execution_started_at || (it && it.execution_started_at) || "",
        execution_finished_at: raw.execution_finished_at || (it && it.execution_finished_at) || "",
        telemetry,
      });
    });

    let rawEdges = pm && Array.isArray(pm.edges)
      ? pm.edges
      : (dag && Array.isArray(dag.edges) ? dag.edges : null);

    if (!rawEdges) {
      rawEdges = [];
      nodes.forEach((n) => {
        (n.depends_on || []).forEach((dep) => {
          const depStr = String(dep || "").trim();
          if (!depStr) return;
          const depUid = depStr.includes("/") ? depStr : `${n.epic_id}/${depStr}`;
          if (seenUids.has(depUid)) {
            rawEdges.push({
              from: n.uid,
              to: depUid,
              rel: "depends_on",
              cross_epic: depUid.split("/")[0] !== n.epic_id,
            });
          }
        });
      });
    }

    const edges = [];
    const seenEdge = new Set();
    rawEdges.forEach((e) => {
      if (!e || !e.from || !e.to) return;
      const rel = String(e.rel || "depends_on");
      if (rel !== "depends_on" && rel !== "moved_to") return;
      if (!seenUids.has(e.from) || !seenUids.has(e.to) || e.from === e.to) return;
      const key = `${e.from}->${e.to}:${rel}`;
      if (seenEdge.has(key)) return;
      seenEdge.add(key);
      edges.push({
        from: e.from,
        to: e.to,
        rel,
        cross_epic: e.cross_epic != null ? Boolean(e.cross_epic) : (e.from.split("/")[0] !== e.to.split("/")[0]),
      });
    });

    computeProgressMapTopology(nodes, edges);

    // Populate depends_on labels from edges when absent on node
    const depsByNode = new Map();
    edges.forEach((e) => {
      if (!depsByNode.has(e.from)) depsByNode.set(e.from, []);
      const target = nodes.find((n) => n.uid === e.to);
      depsByNode.get(e.from).push(target ? (target.epic_id === e.from.split("/")[0] ? target.id : target.uid) : e.to);
    });
    nodes.forEach((n) => {
      if (!n.depends_on || !n.depends_on.length) {
        n.depends_on = depsByNode.get(n.uid) || [];
      }
    });

    return { nodes, edges };
  }

  const STANDING_LEDGER_STAGES = new Set(["CRM", "WCH", "IDE", "NOT", "PAP"]);
  const STANDING_LEDGER_SUFFIX_RE = /_(?:CRM|WCH|IDE|NOT|PAP)$/i;
  const STANDING_LEDGER_STREAMS = new Set(["crm", "ideas", "watchlist", "notes", "papers"]);
  const _HUMAN_CLAIM_HANDLES = new Set(["owner", "human", "user", "admin", "me", "self"]);

  function _isHumanHandle(rawHandle) {
    const raw = String(rawHandle || "").trim().toLowerCase();
    if (!raw) return true;
    if (_HUMAN_CLAIM_HANDLES.has(raw.replace(/^@/, ""))) return true;
    if (/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(raw)) return true;
    return false;
  }

  function isCardActivelyExecutingByAgent(card, ctxState) {
    if (!card || typeof card !== "object") return false;
    const status = String(card.status || "").toLowerCase();
    if (status !== "in_progress") return false;
    if (card.hold === true || String(card.hold || "").toLowerCase() === "true") return false;
    if (String(card.awaiting || "").trim()) return false;
    if (String(card.effective_status || "").toLowerCase() === "held") return false;

    const ctx = ctxState && typeof ctxState === "object" ? ctxState : {};
    const _snap = ctx.snapshot || (ctx.board || ctx.items ? ctx : null) || (typeof SNAP !== "undefined" ? SNAP : {}) || {};
    const _wt = ctx.worktreesData || (typeof state !== "undefined" && state ? state.worktreesData : null);
    const nowMs = typeof ctx.nowMs === "number" && Number.isFinite(ctx.nowMs) ? ctx.nowMs : Date.now();
    const board = (_snap && _snap.board) || {};
    const presence = Array.isArray(board.presence) ? board.presence : [];
    const cardActor = String(card.claimed_by || card.agent || card.actor || "").trim();

    // 1. Live active presence entry matching card or non-human agent
    for (let i = 0; i < presence.length; i += 1) {
      const p = presence[i];
      if (!p || p.is_active === false || p.stale === true) continue;
      const pAgent = String(p.agent || "").trim();
      const pCard = String(p.card || "").trim();
      const pEpic = String(p.epic || "").trim();
      if (pCard && pCard === card.id && (!pEpic || !card.epic_id || pEpic === card.epic_id)) {
        if (!pAgent || !_isHumanHandle(pAgent) || Boolean(p.tool)) return true;
      }
      if (pAgent && !_isHumanHandle(pAgent) && cardActor && pAgent === cardActor && (!pCard || pCard === card.id)) {
        return true;
      }
    }

    // 2. Active linked worktree binding
    const wtRows = _wt && Array.isArray(_wt.worktrees) ? _wt.worktrees : [];
    for (let i = 0; i < wtRows.length; i += 1) {
      const w = wtRows[i];
      if (!w || w.is_primary) continue;
      const ms = String(w.merge_status || w.status || "").toLowerCase();
      if (ms === "prunable" || ms === "clean_merged") continue;
      const bc = w.bound_card;
      const matchesBound = Boolean(
        bc && (
          (card.uid && bc.uid === card.uid) ||
          (bc.id === card.id && (!bc.epic_id || !card.epic_id || bc.epic_id === card.epic_id))
        )
      );
      const matchesWtPath = Boolean(card.worktree && w.path && w.path === card.worktree);
      if ((matchesBound || matchesWtPath) && !_isHumanHandle(cardActor || "agent")) {
        return true;
      }
      if (matchesBound && (!cardActor || !_isHumanHandle(cardActor))) {
        return true;
      }
    }

    // 3. Recent non-human agent handle / session_tool / claimed_session_id
    if (_isHumanHandle(cardActor)) return false;
    const reclaimCfg = board.reclaim_config || {};
    const maxIdleMin = Math.max(Number(reclaimCfg.idle_timeout_minutes) || 60, 120);
    const claimTsMs = Math.max(
      parseRecencyEpochMs(card.claimed_at),
      parseRecencyEpochMs(card.started_at),
      parseRecencyEpochMs(card.execution_started_at),
      parseRecencyEpochMs(card.updated_at)
    );
    if (!claimTsMs) return false;
    const ageMin = (nowMs - claimTsMs) / 60000;
    if (ageMin < -10 || ageMin > maxIdleMin) return false;
    const hasSession = Boolean(
      String(card.session_tool || "").trim() ||
      String(card.claimed_session_id || "").trim() ||
      String(card.session_id || "").trim()
    );
    return hasSession || Boolean(cardActor);
  }

  function collectLiveSwarmContext(snap, worktreesData, opts) {
    const o = opts && typeof opts === "object" ? opts : {};
    const s = snap || (typeof SNAP !== "undefined" ? SNAP : {}) || {};
    const wt = worktreesData || (typeof state !== "undefined" && state ? state.worktreesData : null);
    const board = (s && s.board) || {};
    const rawPres = Array.isArray(board.presence) ? board.presence : [];
    const activePresence = rawPres.filter((p) => p && p.is_active !== false && p.stale !== true);
    const wtRows = wt && Array.isArray(wt.worktrees) ? wt.worktrees : [];
    const activeLinkedWorktrees = wtRows.filter((w) => {
      if (!w || w.is_primary) return false;
      const ms = String(w.merge_status || w.status || "").toLowerCase();
      if (ms === "prunable" || ms === "clean_merged") return false;
      const br = String(w.branch || "");
      const dp = String(w.display_path || w.path || "");
      return Boolean(
        w.bound_card ||
        Number(w.dirty_files || 0) > 0 ||
        Number(w.ahead_commits || 0) > 0 ||
        /swarm|eos\//i.test(br) ||
        /swarm/i.test(dp) ||
        (w.provider && w.provider !== "manual")
      );
    });

    const nodes = Array.isArray(o.nodes) ? o.nodes : (Array.isArray(s.items) ? s.items.filter((i) => i && i.item_kind === "card") : []);
    const epics = Array.isArray(o.epics) ? o.epics : (Array.isArray(s.epics) ? s.epics : []);
    const liveSwarmEpics = new Set();
    const cardEpicById = new Map();
    nodes.forEach((n) => {
      if (n && n.id && n.epic_id) {
        if (!cardEpicById.has(n.id)) cardEpicById.set(n.id, new Set());
        cardEpicById.get(n.id).add(n.epic_id);
      }
      if (n && n.epic_id && isCardActivelyExecutingByAgent(n, { snapshot: s, worktreesData: wt, nowMs: o.nowMs })) {
        liveSwarmEpics.add(n.epic_id);
      }
    });

    activePresence.forEach((p) => {
      const pEp = String(p.epic || "").trim();
      if (pEp) liveSwarmEpics.add(pEp);
      const pCard = String(p.card || "").trim();
      if (!pEp && pCard && cardEpicById.has(pCard)) {
        const eps = cardEpicById.get(pCard);
        if (eps.size === 1) liveSwarmEpics.add(Array.from(eps)[0]);
      }
    });

    const knownEpicIds = epics.map((e) => e && e.id).filter(Boolean);
    activeLinkedWorktrees.forEach((w) => {
      if (w.bound_card && w.bound_card.epic_id) {
        liveSwarmEpics.add(w.bound_card.epic_id);
      }
      const hay = `${w.branch || ""} ${w.display_path || ""} ${w.path || ""}`.toLowerCase();
      knownEpicIds.forEach((eid) => {
        if (hay.includes(eid.toLowerCase())) liveSwarmEpics.add(eid);
      });
    });

    const swarmWorktreeCount = activeLinkedWorktrees.filter((w) => {
      const hay = `${w.branch || ""} ${w.display_path || ""} ${w.path || ""}`.toLowerCase();
      return Boolean(w.bound_card || w.provider === "antigravity" || hay.includes("swarm"));
    }).length;
    const activeWorkerCount = Math.max(activePresence.length, swarmWorktreeCount);

    return {
      activePresence,
      activeLinkedWorktrees,
      liveSwarmEpics,
      activeWorkerCount,
    };
  }

  function isStandingLedgerEpic(epicId, epicNodes, epicMeta) {
    const id = String(epicId || "");
    if (STANDING_LEDGER_SUFFIX_RE.test(id)) return true;
    const streamId = String((epicMeta && epicMeta.stream_id) || "").toLowerCase();
    if (streamId && STANDING_LEDGER_STREAMS.has(streamId)) return true;
    if (Array.isArray(epicNodes) && epicNodes.length > 0) {
      return epicNodes.every((n) => {
        const st = String(n.stage || "").toUpperCase();
        const status = String(n.status || "").toLowerCase();
        return STANDING_LEDGER_STAGES.has(st) || status === "deferred";
      });
    }
    return false;
  }

  function _normRecencyTs(ts) {
    const s = String(ts || "").trim();
    if (!s) return "";
    const m = s.match(/^(\d{4}-\d{2}-\d{2})(?:[T ](\d{2}:\d{2})(?::(\d{2}))?)?/);
    if (!m) return "";
    return `${m[1]} ${m[2] || "00:00"}:${m[3] || "00"}`;
  }

  function _maxRecencyTs(a, b) {
    const na = _normRecencyTs(a);
    const nb = _normRecencyTs(b);
    if (!na) return nb;
    if (!nb) return na;
    return nb > na ? nb : na;
  }

  function _buildEpicStatsEntries(nodes, epics, opts) {
    const o = opts && typeof opts === "object" ? opts : {};
    const epicList = Array.isArray(epics) ? epics : [];
    const epicMeta = new Map(epicList.map((e) => [e.id, e]));
    const _snap = o.snapshot || (typeof SNAP !== "undefined" ? SNAP : {}) || {};
    const _wt = o.worktreesData || (typeof state !== "undefined" && state ? state.worktreesData : null);
    const swarmCtx = collectLiveSwarmContext(_snap, _wt, { nodes, epics: epicList, nowMs: o.nowMs });
    const statsByEpic = new Map();
    const nodesByEpic = new Map();
    const maxEpoch = (cur, ts) => {
      const ms = parseRecencyEpochMs(ts);
      return ms > cur ? ms : cur;
    };
    (Array.isArray(nodes) ? nodes : []).forEach((n) => {
      const ep = (n && n.epic_id) || "";
      if (!ep) return;
      if (!nodesByEpic.has(ep)) nodesByEpic.set(ep, []);
      nodesByEpic.get(ep).push(n);
      if (!statsByEpic.has(ep)) {
        const meta = epicMeta.get(ep);
        let initMs = maxEpoch(0, meta && meta.updated_at);
        initMs = maxEpoch(initMs, meta && meta.last_checkpoint);
        statsByEpic.set(ep, {
          epic_id: ep,
          epic_num: epicNumOf(n) || epicNumOf(meta) || 0,
          active: 0,
          liveAgents: 0,
          open: 0,
          total: 0,
          deferredCount: 0,
          updatedMs: initMs,
        });
      }
      const st = statsByEpic.get(ep);
      st.total += 1;
      const rawStatus = String(n.status || "").toLowerCase();
      const eff = n.effective_status || rawStatus;
      const isPaused = Boolean(n.hold || (n.awaiting && String(n.awaiting).trim()) || eff === "held");
      if (isCardActivelyExecutingByAgent(n, { snapshot: _snap, worktreesData: _wt, nowMs: o.nowMs })) {
        st.liveAgents += 1;
      }
      if (!isPaused && (eff === "claimed" || rawStatus === "in_progress" || n.claimed)) st.active += 1;
      if (!["done", "moved", "dropped", "deferred"].includes(rawStatus)) st.open += 1;
      if (rawStatus === "deferred") st.deferredCount += 1;
      st.updatedMs = maxEpoch(st.updatedMs, n.completed_at);
      st.updatedMs = maxEpoch(st.updatedMs, n.execution_finished_at);
      st.updatedMs = maxEpoch(st.updatedMs, n.execution_started_at);
      st.updatedMs = maxEpoch(st.updatedMs, n.updated_at);
      st.updatedMs = maxEpoch(st.updatedMs, n.declared_updated_at);
      st.updatedMs = maxEpoch(st.updatedMs, n.claimed_at);
      st.updatedMs = maxEpoch(st.updatedMs, n.started_at);
      st.updatedMs = maxEpoch(st.updatedMs, n.created_at);
    });
    epicList.forEach((e) => {
      if (!e || !e.id || statsByEpic.has(e.id)) return;
      const ss = e.status_summary || {};
      const active = Number(ss.in_progress || 0);
      const open = Number(ss.todo || 0) + Number(ss.blocked || 0) + active;
      const total = Number(ss.total != null ? ss.total : e.cards_count || 0);
      const deferredCount = Number(ss.deferred || 0);
      let ms = maxEpoch(0, e.updated_at);
      ms = maxEpoch(ms, e.last_checkpoint);
      statsByEpic.set(e.id, {
        epic_id: e.id,
        epic_num: epicNumOf(e),
        active,
        liveAgents: 0,
        open,
        total,
        deferredCount,
        updatedMs: ms,
      });
    });
    if (!statsByEpic.size) return [];
    const entries = Array.from(statsByEpic.values()).map((st) => {
      const meta = epicMeta.get(st.epic_id);
      const metaHealth = String((meta && (meta.health || meta.status)) || "").toLowerCase();
      const isDeferred = metaHealth === "deferred" || (st.total > 0 && st.deferredCount >= st.total && st.open === 0);
      return {
        ...st,
        isLiveSwarm: swarmCtx.liveSwarmEpics.has(st.epic_id),
        isDeferred,
        isLedger: isStandingLedgerEpic(st.epic_id, nodesByEpic.get(st.epic_id), meta),
      };
    });
    const eligible = o.requireCards === true
      ? entries.filter((c) => c.total > 0)
      : entries;
    const nonLedger = eligible.filter((c) => !c.isLedger);
    return nonLedger.length ? nonLedger : eligible;
  }

  function pickPresentEpic(nodes, epics, opts) {
    const pool = _buildEpicStatsEntries(nodes, epics, opts);
    if (!pool.length) {
      return { epicId: "all", mode: "recent", updatedMs: 0 };
    }
    pool.sort((a, b) => {
      if (a.isLiveSwarm !== b.isLiveSwarm) return b.isLiveSwarm ? 1 : -1;
      if ((a.liveAgents > 0) !== (b.liveAgents > 0)) return b.liveAgents > 0 ? 1 : -1;
      if ((a.active > 0) !== (b.active > 0)) return b.active > 0 ? 1 : -1;
      if (a.updatedMs !== b.updatedMs) {
        if (a.updatedMs === 0 || b.updatedMs === 0) return a.updatedMs > 0 ? -1 : 1;
        return b.updatedMs - a.updatedMs;
      }
      if (a.active !== b.active) return b.active - a.active;
      if (b.epic_num !== a.epic_num) return b.epic_num - a.epic_num;
      return naturalCmp(b.epic_id, a.epic_id);
    });
    const top = pool[0];
    return {
      epicId: (top && top.epic_id) || "all",
      mode: top && (top.isLiveSwarm || top.active > 0) ? "active" : "recent",
      updatedMs: (top && top.updatedMs) || 0,
    };
  }

  function pickHighestNumberEpicId(nodes, epics, opts) {
    const pool = _buildEpicStatsEntries(nodes, epics, opts);
    if (!pool.length) return "all";
    pool.sort((a, b) => {
      if (b.epic_num !== a.epic_num) return b.epic_num - a.epic_num;
      if (a.updatedMs !== b.updatedMs) {
        if (a.updatedMs === 0 || b.updatedMs === 0) return a.updatedMs > 0 ? -1 : 1;
        return b.updatedMs - a.updatedMs;
      }
      return naturalCmp(b.epic_id, a.epic_id);
    });
    return (pool[0] && pool[0].epic_id) || "all";
  }

  function pickLatestActiveEpicId(nodes, epics, opts) {
    const pool = _buildEpicStatsEntries(nodes, epics, opts);
    if (!pool.length) return "all";
    const nonDeferred = pool.filter((e) => !e.isDeferred);
    const candidates = nonDeferred.length ? nonDeferred : pool;
    candidates.sort((a, b) => {
      if (a.isLiveSwarm !== b.isLiveSwarm) return b.isLiveSwarm ? 1 : -1;
      if ((a.liveAgents > 0) !== (b.liveAgents > 0)) return b.liveAgents > 0 ? 1 : -1;
      if ((a.active > 0) !== (b.active > 0)) return b.active > 0 ? 1 : -1;
      if (a.updatedMs !== b.updatedMs) {
        if (a.updatedMs === 0 || b.updatedMs === 0) return a.updatedMs > 0 ? -1 : 1;
        return b.updatedMs - a.updatedMs;
      }
      if (b.epic_num !== a.epic_num) return b.epic_num - a.epic_num;
      return naturalCmp(b.epic_id, a.epic_id);
    });
    return (candidates[0] && candidates[0].epic_id) || "all";
  }

  function pickRecentEpicId(nodes, epics, opts) {
    return pickPresentEpic(nodes, epics, opts).epicId;
  }

  function pickLatestEpicId(nodes, epics, opts) {
    return pickLatestActiveEpicId(nodes, epics, opts);
  }

  function pickJumpToNowTarget(nodes, epics, ctxState) {
    const list = Array.isArray(nodes) ? nodes : [];
    const epicList = Array.isArray(epics) ? epics : [];
    const ctx = ctxState && typeof ctxState === "object" ? ctxState : {};
    const _snap = ctx.snapshot || (typeof SNAP !== "undefined" ? SNAP : {}) || {};
    const _wt = ctx.worktreesData || (typeof state !== "undefined" && state ? state.worktreesData : null);
    const swarmCtx = collectLiveSwarmContext(_snap, _wt, { nodes: list, epics: epicList, nowMs: ctx.nowMs });
    const epicMeta = new Map(epicList.map((e) => [e && e.id, e]));
    const isPaused = (n) => Boolean(
      n && (n.hold === true || String(n.hold || "").toLowerCase() === "true" || String(n.awaiting || "").trim() || String(n.effective_status || "").toLowerCase() === "held")
    );
    const isNonDeferred = (n) => {
      if (!n) return false;
      const st = String(n.status || "").toLowerCase();
      if (st === "deferred" || st === "done" || st === "moved" || st === "dropped") return false;
      const meta = epicMeta.get(n.epic_id);
      return String((meta && (meta.health || meta.status)) || "").toLowerCase() !== "deferred";
    };
    const nodeRecency = (n) => Math.max(
      parseRecencyEpochMs(n && n.execution_started_at),
      parseRecencyEpochMs(n && n.updated_at),
      parseRecencyEpochMs(n && n.claimed_at),
      parseRecencyEpochMs(n && n.started_at),
      parseRecencyEpochMs(n && n.created_at)
    );
    const prioVal = (n) => (n && n.priority != null && Number.isFinite(Number(n.priority)) ? Number(n.priority) : 9999);

    // Tier 1: Live active agent/swarm card
    const tier1 = list
      .filter((n) => isCardActivelyExecutingByAgent(n, { snapshot: _snap, worktreesData: _wt, nowMs: ctx.nowMs }))
      .sort((a, b) => (nodeRecency(b) - nodeRecency(a)) || (prioVal(a) - prioVal(b)) || naturalCmp(a.id, b.id));
    if (tier1.length) {
      return { kind: "card", tier: 1, card: tier1[0], epic_id: tier1[0].epic_id };
    }

    // Tier 2: Ready/todo frontier card on the most recently active swarm/non-deferred epic
    const epicStats = _buildEpicStatsEntries(list, epicList, { requireCards: true, snapshot: _snap, worktreesData: _wt, nowMs: ctx.nowMs })
      .filter((e) => !e.isDeferred);
    const epicRankById = new Map();
    epicStats
      .slice()
      .sort((a, b) => {
        if (a.isLiveSwarm !== b.isLiveSwarm) return b.isLiveSwarm ? 1 : -1;
        if ((a.active > 0) !== (b.active > 0)) return b.active > 0 ? 1 : -1;
        if (a.updatedMs !== b.updatedMs) return b.updatedMs - a.updatedMs;
        return (b.epic_num - a.epic_num) || naturalCmp(b.epic_id, a.epic_id);
      })
      .forEach((e, idx) => epicRankById.set(e.epic_id, idx));

    const frontierCandidates = list
      .filter((n) => {
        if (!isNonDeferred(n) || isPaused(n)) return false;
        const st = String(n.status || "").toLowerCase();
        const eff = String(n.effective_status || st).toLowerCase();
        return eff === "ready" || st === "ready" || st === "todo";
      })
      .sort((a, b) => {
        const al = swarmCtx.liveSwarmEpics.has(a.epic_id) ? 0 : 1;
        const bl = swarmCtx.liveSwarmEpics.has(b.epic_id) ? 0 : 1;
        if (al !== bl) return al - bl;
        const ra = epicRankById.has(a.epic_id) ? epicRankById.get(a.epic_id) : 9999;
        const rb = epicRankById.has(b.epic_id) ? epicRankById.get(b.epic_id) : 9999;
        if (ra !== rb) return ra - rb;
        const ae = String(a.effective_status || a.status || "").toLowerCase() === "ready" ? 0 : 1;
        const be = String(b.effective_status || b.status || "").toLowerCase() === "ready" ? 0 : 1;
        if (ae !== be) return ae - be;
        if (prioVal(a) !== prioVal(b)) return prioVal(a) - prioVal(b);
        return naturalCmp(a.id, b.id);
      });
    if (frontierCandidates.length) {
      return { kind: "card", tier: 2, card: frontierCandidates[0], epic_id: frontierCandidates[0].epic_id };
    }

    // Tier 3: Final fallback — idle/human in_progress card
    const tier3 = list
      .filter((n) => String((n && n.status) || "").toLowerCase() === "in_progress")
      .sort((a, b) => {
        const pa = isPaused(a) ? 1 : 0;
        const pb = isPaused(b) ? 1 : 0;
        if (pa !== pb) return pa - pb;
        return (nodeRecency(b) - nodeRecency(a)) || naturalCmp(a.id, b.id);
      });
    if (tier3.length) {
      return { kind: "card", tier: 3, card: tier3[0], epic_id: tier3[0].epic_id };
    }

    const fallbackEpic = pickPresentEpic(list, epicList, { requireCards: true, snapshot: _snap, worktreesData: _wt, nowMs: ctx.nowMs }).epicId;
    return { kind: "lane", tier: 4, card: null, epic_id: fallbackEpic };
  }

  function getActiveEpicIdSet(nodes, epics) {
    const epicList = Array.isArray(epics) ? epics : [];
    const epicMeta = new Map(epicList.map((e) => [e && e.id, e]));
    const activeIds = new Set();
    const nodesByEpic = new Map();
    (Array.isArray(nodes) ? nodes : []).forEach((n) => {
      const ep = (n && n.epic_id) || "";
      if (!ep) return;
      if (!nodesByEpic.has(ep)) nodesByEpic.set(ep, []);
      nodesByEpic.get(ep).push(n);
    });
    nodesByEpic.forEach((epNodes, epId) => {
      const meta = epicMeta.get(epId);
      const epStatus = String((meta && meta.status) || "").toLowerCase();
      if (epStatus === "complete" || epStatus === "superseded" || epStatus === "deferred") return;
      if (isStandingLedgerEpic(epId, epNodes, meta)) return;
      const hasOpen = epNodes.some(
        (n) => !["done", "moved", "dropped", "deferred"].includes(String((n && n.status) || "").toLowerCase())
      );
      if (hasOpen || epStatus === "active") activeIds.add(epId);
    });
    return activeIds;
  }

  function pickDefaultProgressMapEpic(nodes, epics) {
    if (!Array.isArray(nodes) || nodes.length <= 80) return "all";
    const activeIds = getActiveEpicIdSet(nodes, epics);
    if (activeIds.size >= 2) {
      const activeNodeCount = nodes.filter((n) => activeIds.has(n && n.epic_id)).length;
      if (activeNodeCount > 0 && activeNodeCount <= 80) return "__active__";
    }
    return pickPresentEpic(nodes, epics, { requireCards: true }).epicId;
  }

  function progressMapNodeColor(node, colorMode) {
    if (isActorColorMode(colorMode)) {
      return getActorColorVar(resolveNodeDisplayAgent(node));
    }
    const bucket = progressMapStatusBucket(node);
    if (bucket === "done") return "var(--ok)";
    if (bucket === "held") return "var(--warn)";
    if (bucket === "active") return "var(--claimed)";
    if (bucket === "blocked") return "var(--danger)";
    if (bucket === "ready") return "var(--accent)";
    const eff = String((node && (node.effective_status || node.status)) || "todo").toLowerCase();
    if (eff === "deferred" || eff === "sorry") return "var(--warn)";
    return "var(--text-muted)";
  }

  function progressMapStatusBucket(node) {
    const eff = String((node && (node.effective_status || node.status)) || "todo").toLowerCase();
    const raw = String((node && node.status) || "todo").toLowerCase();
    if (raw === "done" || raw === "moved" || raw === "dropped") return "done";
    if (node && (node.hold === true || String(node.hold || "").toLowerCase() === "true" || String(node.awaiting || "").trim())) return "held";
    if (eff === "held" || raw === "held") return "held";
    if (eff === "claimed" || raw === "in_progress" || (node && node.claimed)) return "active";
    if (eff === "blocked" || raw === "blocked") return "blocked";
    if (eff === "ready") return "ready";
    return "todo";
  }

  function _sortProgressMapEpics(epicBuckets, epics, ctxState) {
    const ctx = ctxState && typeof ctxState === "object" ? ctxState : {};
    const _snap = ctx.snapshot || (typeof SNAP !== "undefined" ? SNAP : {}) || {};
    const _wt = ctx.worktreesData || (typeof state !== "undefined" && state ? state.worktreesData : null);
    const allNodesFlat = [];
    epicBuckets.forEach((arr) => allNodesFlat.push(...arr));
    const swarmCtx = collectLiveSwarmContext(_snap, _wt, { nodes: allNodesFlat, epics, nowMs: ctx.nowMs });
    const epicMetaMap = new Map((Array.isArray(epics) ? epics : []).map((e) => [e && e.id, e]));
    const rows = Array.from(epicBuckets.keys()).map((ep) => {
      const epNodes = epicBuckets.get(ep) || [];
      const meta = epicMetaMap.get(ep) || null;
      const epicNum = epicNumOf(meta) || (epNodes[0] ? epicNumOf(epNodes[0]) : 0) || 0;
      const hasLiveAgent = epNodes.some((n) => isCardActivelyExecutingByAgent(n, { snapshot: _snap, worktreesData: _wt, nowMs: ctx.nowMs }));
      const isLiveSwarm = swarmCtx.liveSwarmEpics.has(ep) || hasLiveAgent;
      const hasActive = epNodes.some((n) => progressMapStatusBucket(n) === "active");
      const isLedger = isStandingLedgerEpic(ep, epNodes, meta);
      let updatedMs = 0;
      const takeMs = (ts) => {
        const ms = parseRecencyEpochMs(ts);
        if (ms > updatedMs) updatedMs = ms;
      };
      if (meta) {
        takeMs(meta.updated_at);
        takeMs(meta.last_checkpoint);
      }
      epNodes.forEach((n) => {
        takeMs(n.completed_at);
        takeMs(n.execution_finished_at);
        takeMs(n.execution_started_at);
        takeMs(n.updated_at);
        takeMs(n.declared_updated_at);
        takeMs(n.claimed_at);
        takeMs(n.started_at);
        takeMs(n.created_at);
      });
      return { ep, epicNum, isLiveSwarm, hasLiveAgent, hasActive, isLedger, updatedMs };
    });
    rows.sort((a, b) => {
      // Standing ledger epics always grouped cleanly at the bottom
      if (a.isLedger !== b.isLedger) return a.isLedger ? 1 : -1;
      // Live-swarm epics always sorted first
      if (a.isLiveSwarm !== b.isLiveSwarm) return b.isLiveSwarm ? 1 : -1;
      // Epics with actively claimed / in_progress cards next
      if (a.hasActive !== b.hasActive) return b.hasActive ? 1 : -1;
      if (a.hasActive && b.hasActive) {
        if (a.updatedMs !== b.updatedMs) return b.updatedMs - a.updatedMs;
        if (b.epicNum !== a.epicNum) return b.epicNum - a.epicNum;
        return NATURAL_COLLATOR.compare(b.ep, a.ep);
      }
      // Non-ledger (and ledger) epics sorted by epic_num descending, tie-break updated_at desc
      if (b.epicNum !== a.epicNum) return b.epicNum - a.epicNum;
      if (a.updatedMs !== b.updatedMs) return b.updatedMs - a.updatedMs;
      return NATURAL_COLLATOR.compare(b.ep, a.ep);
    });
    return rows;
  }

  function buildSubwayMapSvgString(nodes, edges, opts) {
    const options = opts || {};
    const colorMode = isActorColorMode(options.colorMode) ? "actor" : "status";
    const list = Array.isArray(nodes) ? nodes : [];
    if (!list.length) {
      return `<svg id="pmSvg" class="pm-svg" viewBox="0 0 640 120" width="640" height="120" role="img" aria-label="${esc(t("progress_map.subway_aria"))}"><text x="320" y="64" text-anchor="middle" fill="var(--text-muted)" font-size="13">${esc(t("progress_map.empty_scope"))}</text></svg>`;
    }

    const epicBuckets = new Map();
    list.forEach((n) => {
      const ep = n.epic_id || "EPIC";
      if (!epicBuckets.has(ep)) epicBuckets.set(ep, []);
      epicBuckets.get(ep).push(n);
    });
    const sortedEpics = _sortProgressMapEpics(epicBuckets, options.epics, { snapshot: options.snapshot, worktreesData: options.worktreesData, nowMs: options.nowMs });
    const epicOrder = sortedEpics.map((r) => r.ep);
    const activeByEpic = new Map(sortedEpics.map((r) => [r.ep, r.hasActive]));
    const liveSwarmByEpic = new Map(sortedEpics.map((r) => [r.ep, r.isLiveSwarm]));

    const MAX_STACK_ROWS = 4;
    const SUB_COL_W = 104;
    const DEPTH_GAP = 40;
    const ROW_H = 54;
    const LANE_PAD_TOP = 30;
    const LANE_PAD_BOT = 24;
    const LEFT_RAIL_W = 176;

    // Compute global width needed for each topological depth so cross-epic edges flow cleanly left->right
    let maxDepth = 0;
    const maxSubColsByDepth = new Map();
    epicOrder.forEach((ep) => {
      const countsAtDepth = new Map();
      epicBuckets.get(ep).forEach((n) => {
        const d = Math.max(0, Number(n.depth || 0));
        if (d > maxDepth) maxDepth = d;
        countsAtDepth.set(d, (countsAtDepth.get(d) || 0) + 1);
      });
      countsAtDepth.forEach((cnt, d) => {
        const subCols = Math.max(1, Math.ceil(cnt / MAX_STACK_ROWS));
        if (subCols > (maxSubColsByDepth.get(d) || 1)) maxSubColsByDepth.set(d, subCols);
      });
    });

    const depthStartX = new Map();
    let curX = LEFT_RAIL_W + 44;
    for (let d = 0; d <= maxDepth; d += 1) {
      depthStartX.set(d, curX);
      const subCols = maxSubColsByDepth.get(d) || 1;
      curX += subCols * SUB_COL_W + DEPTH_GAP;
    }
    const svgW = Math.max(680, curX + 24);

    const byUid = new Map();
    const lanes = [];
    const placedNodes = [];
    let curY = 24;

    epicOrder.forEach((ep, epIdx) => {
      const epNodes = epicBuckets.get(ep).slice().sort((a, b) => {
        const da = Number(a.depth || 0);
        const db = Number(b.depth || 0);
        if (da !== db) return da - db;
        const pa = a.priority == null ? 9999 : Number(a.priority);
        const pb = b.priority == null ? 9999 : Number(b.priority);
        if (pa !== pb) return pa - pb;
        return NATURAL_COLLATOR.compare(a.id, b.id);
      });

      const byDepth = new Map();
      let maxRowsUsed = 1;
      epNodes.forEach((n) => {
        const d = Math.max(0, Number(n.depth || 0));
        if (!byDepth.has(d)) byDepth.set(d, []);
        byDepth.get(d).push(n);
      });
      byDepth.forEach((arr) => {
        const rowsUsed = Math.min(MAX_STACK_ROWS, arr.length);
        if (rowsUsed > maxRowsUsed) maxRowsUsed = rowsUsed;
      });

      const laneH = Math.max(82, LANE_PAD_TOP + maxRowsUsed * ROW_H + LANE_PAD_BOT);
      const railY = curY + LANE_PAD_TOP + Math.floor(((maxRowsUsed - 1) * ROW_H) / 2);
      const doneCnt = epNodes.filter((n) => progressMapStatusBucket(n) === "done").length;
      const laneColor = `var(--actor-${epIdx % 8})`;
      lanes.push({
        epic_id: ep,
        epic_title: epNodes[0].epic_title || "",
        topY: curY,
        height: laneH,
        railY,
        color: laneColor,
        done: doneCnt,
        total: epNodes.length,
        hasActive: Boolean(activeByEpic.get(ep)),
        isLiveSwarm: Boolean(liveSwarmByEpic.get(ep)),
      });

      byDepth.forEach((arr, d) => {
        const baseX = depthStartX.get(d) || (LEFT_RAIL_W + 44);
        arr.forEach((n, idx) => {
          const subCol = Math.floor(idx / MAX_STACK_ROWS);
          const subRow = idx % MAX_STACK_ROWS;
          const x = baseX + subCol * SUB_COL_W;
          const y = curY + LANE_PAD_TOP + subRow * ROW_H;
          const placed = { ...n, x, y };
          placedNodes.push(placed);
          byUid.set(placed.uid, placed);
        });
      });

      curY += laneH + 10;
    });

    const svgH = Math.max(140, curY + 14);
    const parts = [];
    parts.push(`<svg id="pmSvg" class="pm-svg pm-svg-subway" viewBox="0 0 ${svgW} ${svgH}" width="${svgW}" height="${svgH}" role="img" aria-label="${esc(t("progress_map.live_subway_aria"))}">`);

    // Lane bands, left-edge epic accent pills, and labels
    lanes.forEach((ln, idx) => {
      const isPresent = idx === 0;
      const bandFill = idx % 2 === 1 ? "var(--bg-elevated)" : "transparent";
      const bandOpacity = idx % 2 === 1 ? "0.65" : "1";
      const bandAttrs = [
        `class="pm-lane-band${isPresent ? " pm-present-lane" : ""}"`,
        `data-pm-epic="${esc(ln.epic_id)}"`,
        isPresent ? `data-pm-present="true"` : "",
        ln.hasActive ? `data-pm-active="true"` : "",
      ].filter(Boolean).join(" ");
      parts.push(`<rect ${bandAttrs} x="8" y="${ln.topY}" width="${svgW - 16}" height="${ln.height}" rx="10" fill="${bandFill}" opacity="${bandOpacity}" />`);
      parts.push(`<rect x="10" y="${ln.railY - 14}" width="4" height="32" rx="2" fill="${ln.color}" opacity="0.72" />`);
      const epShort = ln.epic_id.length > 18 ? ln.epic_id.slice(0, 17) + "…" : ln.epic_id;
      const pct = ln.total ? Math.round((ln.done / ln.total) * 100) : 0;
      parts.push(`<text x="20" y="${ln.railY - 2}" fill="var(--text-primary)" font-size="12" font-weight="700" font-family="var(--font-mono)" direction="ltr" unicode-bidi="isolate">${esc(epShort)}</text>`);
      parts.push(`<text x="20" y="${ln.railY + 14}" fill="var(--text-muted)" font-size="10.5">${esc(t("progress_map.done_ratio_pct", { done: ln.done, total: ln.total, pct }))}</text>`);
      if (ln.isLiveSwarm) {
        const badgeLbl = t("overview.live_swarm_badge");
        const bw = Math.max(66, badgeLbl.length * 6.2 + 16);
        parts.push(`<rect data-pm-live-swarm-badge="true" x="20" y="${ln.railY + 20}" width="${bw}" height="16" rx="8" fill="color-mix(in srgb, var(--claimed) 18%, var(--bg-surface))" stroke="var(--claimed)" stroke-width="1" />`);
        parts.push(`<text x="${20 + bw / 2}" y="${ln.railY + 31.5}" text-anchor="middle" fill="var(--claimed)" font-size="9.5" font-weight="700">${esc(badgeLbl)}</text>`);
      }
    });

    // Metro dependency curves
    (Array.isArray(edges) ? edges : []).forEach((e) => {
      const fromNode = byUid.get(e.to); // prerequisite
      const toNode = byUid.get(e.from); // dependent
      if (!fromNode || !toNode) return;
      const isCrit = Boolean(fromNode.critical_path && toNode.critical_path && !e.cross_epic);
      const stroke = e.cross_epic ? "var(--warn)" : (isCrit ? "var(--warn)" : "var(--border-strong)");
      const sw = isCrit ? 2.8 : (e.cross_epic ? 2 : 1.8);
      const dash = e.cross_epic ? ' stroke-dasharray="6 4"' : (e.rel === "moved_to" ? ' stroke-dasharray="3 3"' : "");
      let dAttr = "";
      if (toNode.x > fromNode.x + 8) {
        const mx = Math.round((fromNode.x + toNode.x) / 2);
        dAttr = `M ${fromNode.x} ${fromNode.y} C ${mx} ${fromNode.y}, ${mx} ${toNode.y}, ${toNode.x} ${toNode.y}`;
      } else {
        const arcOff = Math.min(36, Math.max(18, Math.abs(toNode.y - fromNode.y) * 0.4 + 16));
        dAttr = `M ${fromNode.x} ${fromNode.y} C ${fromNode.x + arcOff} ${fromNode.y - arcOff}, ${toNode.x - arcOff} ${toNode.y + arcOff}, ${toNode.x} ${toNode.y}`;
      }
      parts.push(`<path d="${dAttr}" fill="none" stroke="${stroke}" stroke-width="${sw}"${dash} stroke-opacity="${isCrit ? "0.92" : "0.78"}" />`);
    });

    // Metro stations
    placedNodes.forEach((n) => {
      const bucket = progressMapStatusBucket(n);
      const isLiveAgent = isCardActivelyExecutingByAgent(n, {
        snapshot: options.snapshot,
        worktreesData: options.worktreesData,
        nowMs: options.nowMs,
      });
      const col = progressMapNodeColor(n, colorMode);
      const displayAgent = resolveNodeDisplayAgent(n);
      const r = n.critical_path ? 11 : 10;
      const idLbl = n.id.length > 13 ? n.id.slice(0, 12) + "…" : n.id;
      const tipText = `${n.id} (${n.epic_id}) — ${n.title} [${statusLabel(n.effective_status)}]${displayAgent ? " · " + displayAgent : ""}`;
      const actorAttr = displayAgent ? ` data-actor="${esc(displayAgent)}"` : "";
      parts.push(`<g class="pm-node pm-station" data-pm-uid="${esc(n.uid)}"${actorAttr} tabindex="0" role="button" aria-label="${esc(tipText)}">`);
      if (n.critical_path) {
        parts.push(`<circle cx="${n.x}" cy="${n.y}" r="${r + 4}" fill="none" stroke="var(--warn)" stroke-width="1.8" stroke-opacity="0.55" />`);
      }
      if (bucket === "active") {
        if (isLiveAgent) {
          parts.push(`<circle class="pm-live-halo" cx="${n.x}" cy="${n.y}" r="${r + 5}" fill="none" stroke="${col}" stroke-width="2.2" stroke-opacity="0.7" />`);
        }
        parts.push(`<circle cx="${n.x}" cy="${n.y}" r="${r}" fill="${col}" stroke="var(--bg-surface)" stroke-width="2.2" />`);
        parts.push(`<circle cx="${n.x}" cy="${n.y}" r="3.2" fill="#ffffff" />`);
      } else if (bucket === "done") {
        parts.push(`<circle cx="${n.x}" cy="${n.y}" r="${r}" fill="${col}" stroke="var(--bg-surface)" stroke-width="2.2" />`);
        parts.push(`<path d="M ${n.x - 4} ${n.y + 0.5} L ${n.x - 1} ${n.y + 3.5} L ${n.x + 4.5} ${n.y - 3}" fill="none" stroke="#ffffff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" />`);
      } else if (bucket === "blocked") {
        parts.push(`<circle cx="${n.x}" cy="${n.y}" r="${r}" fill="${colorMode === "actor" ? col : "var(--danger)"}" stroke="var(--danger)" stroke-width="2.2" />`);
        parts.push(`<line x1="${n.x - 4.5}" y1="${n.y}" x2="${n.x + 4.5}" y2="${n.y}" stroke="#ffffff" stroke-width="2.4" stroke-linecap="round" />`);
      } else if (bucket === "held") {
        parts.push(`<circle cx="${n.x}" cy="${n.y}" r="${r}" fill="${col}" stroke="var(--bg-surface)" stroke-width="2.2" />`);
        parts.push(`<line x1="${n.x - 2.2}" y1="${n.y - 3.5}" x2="${n.x - 2.2}" y2="${n.y + 3.5}" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round" />`);
        parts.push(`<line x1="${n.x + 2.2}" y1="${n.y - 3.5}" x2="${n.x + 2.2}" y2="${n.y + 3.5}" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round" />`);
      } else {
        // todo / ready / waiting_deps / sorry -> dashed open circle
        parts.push(`<circle cx="${n.x}" cy="${n.y}" r="${r}" fill="var(--bg-surface)" stroke="${col}" stroke-width="2.2" stroke-dasharray="4 2.5" />`);
        if (bucket === "ready") {
          parts.push(`<circle cx="${n.x}" cy="${n.y}" r="3" fill="${col}" />`);
        }
      }
      parts.push(`<text x="${n.x}" y="${n.y + 23}" text-anchor="middle" fill="var(--text-primary)" font-size="10.5" font-weight="600" font-family="var(--font-mono)">${esc(idLbl)}</text>`);
      parts.push(`</g>`);
    });

    parts.push(`</svg>`);
    return parts.join("");
  }

  function buildCompletionGridSvgString(nodes, epics, opts) {
    const options = opts || {};
    const colorMode = isActorColorMode(options.colorMode) ? "actor" : "status";
    const list = Array.isArray(nodes) ? nodes : [];
    const W = 960;
    if (!list.length) {
      return `<svg id="pmSvg" class="pm-svg pm-svg-grid" viewBox="0 0 ${W} 120" width="${W}" height="120" role="img" aria-label="${esc(t("progress_map.grid_aria"))}"><text x="${W / 2}" y="64" text-anchor="middle" fill="var(--text-muted)" font-size="13">${esc(t("progress_map.empty_scope"))}</text></svg>`;
    }

    const epicBuckets = new Map();
    list.forEach((n) => {
      const ep = n.epic_id || "EPIC";
      if (!epicBuckets.has(ep)) epicBuckets.set(ep, []);
      epicBuckets.get(ep).push(n);
    });
    const epicTitleMap = new Map((Array.isArray(epics) ? epics : []).map((e) => [e.id, e.title || ""]));
    const sortedEpics = _sortProgressMapEpics(epicBuckets, epics, { snapshot: options.snapshot, worktreesData: options.worktreesData, nowMs: options.nowMs });
    const epicOrder = sortedEpics.map((r) => r.ep);
    const activeByEpic = new Map(sortedEpics.map((r) => [r.ep, r.hasActive]));
    const liveSwarmByEpic = new Map(sortedEpics.map((r) => [r.ep, r.isLiveSwarm]));

    const PAD_X = 16;
    const TILE = 18;
    const GAP = 5;
    const STRIDE = TILE + GAP; // 23px
    const COLS = Math.floor((W - PAD_X * 2 + GAP) / STRIDE); // 40 tiles per row

    const parts = [];
    let curY = 14;

    epicOrder.forEach((ep, idx) => {
      const cards = epicBuckets.get(ep).slice().sort((a, b) => NATURAL_COLLATOR.compare(a.id, b.id));
      const doneCnt = cards.filter((n) => progressMapStatusBucket(n) === "done").length;
      const pct = cards.length ? Math.round((doneCnt / cards.length) * 100) : 0;
      const epTitle = epicTitleMap.get(ep) || cards[0].epic_title || "";
      const headLabel = epTitle ? `${ep} — ${epTitle}` : ep;
      const headShort = headLabel.length > 74 ? headLabel.slice(0, 73) + "…" : headLabel;
      const pillText = `${doneCnt}/${cards.length} · ${pct}%`;
      const pillW = Math.max(76, pillText.length * 7 + 18);
      const pillColor = pct === 100 ? "var(--ok)" : (cards.some((n) => progressMapStatusBucket(n) === "active") ? "var(--claimed)" : "var(--text-secondary)");

      const rows = Math.max(1, Math.ceil(cards.length / COLS));
      const boxH = 34 + rows * STRIDE + 10;
      const isPresent = idx === 0;
      const isActiveEpic = Boolean(activeByEpic.get(ep));
      const boxAttrs = [
        `class="pm-grid-lane${isPresent ? " pm-present-lane" : ""}"`,
        `data-pm-epic="${esc(ep)}"`,
        isPresent ? `data-pm-present="true"` : "",
        isActiveEpic ? `data-pm-active="true"` : "",
      ].filter(Boolean).join(" ");

      parts.push(`<rect ${boxAttrs} x="8" y="${curY}" width="${W - 16}" height="${boxH}" rx="10" fill="var(--bg-elevated)" stroke="var(--border)" stroke-width="1" />`);
      parts.push(`<text x="${PAD_X + 4}" y="${curY + 21}" fill="var(--text-primary)" font-size="12.5" font-weight="700">${esc(headShort)}</text>`);
      let rightBadgeOffset = PAD_X + pillW + 4;
      if (liveSwarmByEpic.get(ep)) {
        const lsLbl = t("overview.live_swarm_badge");
        const lsW = Math.max(72, lsLbl.length * 6.5 + 16);
        const lsX = W - rightBadgeOffset - lsW - 6;
        parts.push(`<rect data-pm-live-swarm-badge="true" x="${lsX}" y="${curY + 7}" width="${lsW}" height="20" rx="10" fill="color-mix(in srgb, var(--claimed) 16%, var(--bg-surface))" stroke="var(--claimed)" stroke-width="1" />`);
        parts.push(`<text x="${lsX + lsW / 2}" y="${curY + 20.5}" text-anchor="middle" fill="var(--claimed)" font-size="10.5" font-weight="700">${esc(lsLbl)}</text>`);
      }
      parts.push(`<rect x="${W - PAD_X - pillW - 4}" y="${curY + 7}" width="${pillW}" height="20" rx="10" fill="var(--bg-subtle)" stroke="${pillColor}" stroke-width="1" stroke-opacity="0.55" />`);
      parts.push(`<text x="${W - PAD_X - pillW / 2 - 4}" y="${curY + 20.5}" text-anchor="middle" fill="${pillColor}" font-size="11" font-weight="700" font-family="var(--font-mono)">${esc(pillText)}</text>`);

      const gridTop = curY + 34;
      cards.forEach((n, idx) => {
        const colIdx = idx % COLS;
        const rowIdx = Math.floor(idx / COLS);
        const tx = PAD_X + 4 + colIdx * STRIDE;
        const ty = gridTop + rowIdx * STRIDE;
        const bucket = progressMapStatusBucket(n);
        const isLiveAgent = isCardActivelyExecutingByAgent(n, {
          snapshot: options.snapshot,
          worktreesData: options.worktreesData,
          nowMs: options.nowMs,
        });
        const col = progressMapNodeColor(n, colorMode);
        const displayAgent = resolveNodeDisplayAgent(n);
        const isOpen = bucket === "todo" || bucket === "ready";
        const tipText = `${n.id} (${n.epic_id}) — ${n.title} [${statusLabel(n.effective_status)}]${displayAgent ? " · " + displayAgent : ""}`;
        const actorAttr = displayAgent ? ` data-actor="${esc(displayAgent)}"` : "";
        parts.push(`<g class="pm-node pm-tile" data-pm-uid="${esc(n.uid)}"${actorAttr} tabindex="0" role="button" aria-label="${esc(tipText)}">`);
        if (bucket === "active") {
          if (isLiveAgent) {
            parts.push(`<rect class="pm-live-tile" x="${tx - 1.5}" y="${ty - 1.5}" width="${TILE + 3}" height="${TILE + 3}" rx="5" fill="none" stroke="${col}" stroke-width="1.8" />`);
          }
          parts.push(`<rect x="${tx}" y="${ty}" width="${TILE}" height="${TILE}" rx="4" fill="${col}" />`);
          parts.push(`<circle cx="${tx + TILE / 2}" cy="${ty + TILE / 2}" r="3" fill="#ffffff" />`);
        } else if (bucket === "blocked") {
          parts.push(`<rect x="${tx}" y="${ty}" width="${TILE}" height="${TILE}" rx="4" fill="${colorMode === "actor" ? col : "var(--danger)"}" stroke="var(--danger)" stroke-width="1.5" />`);
          parts.push(`<line x1="${tx + 5}" y1="${ty + TILE / 2}" x2="${tx + TILE - 5}" y2="${ty + TILE / 2}" stroke="#ffffff" stroke-width="2" stroke-linecap="round" />`);
        } else if (isOpen) {
          parts.push(`<rect x="${tx}" y="${ty}" width="${TILE}" height="${TILE}" rx="4" fill="${col}" fill-opacity="0.18" stroke="${col}" stroke-width="1.4" stroke-dasharray="${bucket === "todo" ? "3 2" : "none"}" />`);
        } else {
          parts.push(`<rect x="${tx}" y="${ty}" width="${TILE}" height="${TILE}" rx="4" fill="${col}" />`);
        }
        parts.push(`</g>`);
      });

      curY += boxH + 10;
    });

    const H = Math.max(120, curY + 6);
    return `<svg id="pmSvg" class="pm-svg pm-svg-grid" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="${esc(t("progress_map.grid_aria"))}">${parts.join("")}</svg>`;
  }

  function formatGanttAxisLabel(ms, spanMs) {
    const d = new Date(ms);
    if (Number.isNaN(d.getTime())) return "";
    const pad2 = (n) => String(n).padStart(2, "0");
    const yyyy = d.getFullYear();
    const mm = pad2(d.getMonth() + 1);
    const dd = pad2(d.getDate());
    const hh = pad2(d.getHours());
    const min = pad2(d.getMinutes());
    if (spanMs < 48 * 3600 * 1000) {
      return `${mm}-${dd} ${hh}:${min}`;
    }
    return `${yyyy}-${mm}-${dd}`;
  }

  function _parseGanttTsMs(raw) {
    if (raw == null || raw === "" || typeof raw === "boolean") return null;
    if (typeof raw === "number") return Number.isFinite(raw) && raw > 0 ? raw : null;
    const s = String(raw).trim();
    if (!s) return null;
    if (/^\d{4}-\d{2}-\d{2}$/.test(s)) {
      const ms = parseRecencyEpochMs(s);
      return ms > 0 ? ms : null;
    }
    return parseRealTimestampMs(s);
  }

  function _ganttStageRank(stage) {
    const idx = QUEUE_STAGES.indexOf(String(stage || "").trim().toUpperCase());
    return idx === -1 ? 999 : idx;
  }

  function buildGanttTimelineSvgString(nodes, edges, opts) {
    const options = opts || {};
    const colorMode = isActorColorMode(options.colorMode) ? "actor" : "status";
    const nowMs = typeof options.nowMs === "number" && Number.isFinite(options.nowMs) ? options.nowMs : Date.now();
    const list = Array.isArray(nodes) ? nodes : [];
    const W = 980;
    if (!list.length) {
      return `<svg id="pmSvg" class="pm-svg pm-svg-gantt" viewBox="0 0 ${W} 120" width="${W}" height="120" role="img" aria-label="${esc(t("progress_map.gantt_aria"))}"><text x="${W / 2}" y="64" text-anchor="middle" fill="var(--text-muted)" font-size="13">${esc(t("progress_map.empty_scope"))}</text></svg>`;
    }

    const _snap = options.snapshot || (typeof SNAP !== "undefined" ? SNAP : {}) || {};
    const _wt = options.worktreesData || (typeof state !== "undefined" && state ? state.worktreesData : null);
    const swarmCtx = collectLiveSwarmContext(_snap, _wt, { nodes: list, epics: options.epics, nowMs });

    const scheduled = [];
    const unscheduled = [];

    list.forEach((n) => {
      const exStartMs = _parseGanttTsMs(n.execution_started_at);
      const stMs = _parseGanttTsMs(n.started_at);
      const clMs = _parseGanttTsMs(n.claimed_at);
      const uMs = _parseGanttTsMs(n.updated_at);
      const cMs = _parseGanttTsMs(n.created_at);
      const exEndMs = _parseGanttTsMs(n.execution_finished_at);
      const compMs = _parseGanttTsMs(n.completed_at);
      const allTs = [exStartMs, stMs, clMs, uMs, cMs, exEndMs, compMs].filter((v) => v !== null);
      if (!allTs.length) {
        unscheduled.push(n);
        return;
      }
      const bucket = progressMapStatusBucket(n);
      const isLiveAgent = isCardActivelyExecutingByAgent(n, { snapshot: _snap, worktreesData: _wt, nowMs });
      const isActive = bucket === "active";
      const isDone = bucket === "done";
      const execStart = exStartMs !== null ? exStartMs : (stMs !== null ? stMs : clMs);
      const startMs = execStart !== null
        ? execStart
        : (uMs !== null ? uMs : (cMs !== null ? cMs : compMs));
      const recentMs = Math.max(...allTs, parseRecencyEpochMs(n.updated_at || n.updated || "") || 0);
      let endMs = startMs;
      if (isActive) {
        endMs = Math.max(startMs, nowMs);
      } else if (isDone) {
        const fin = exEndMs !== null ? exEndMs : (compMs !== null ? compMs : uMs);
        endMs = Math.max(startMs, fin !== null ? fin : startMs);
      } else {
        const fin = exEndMs !== null ? exEndMs : uMs;
        endMs = Math.max(startMs, fin !== null ? fin : startMs);
      }
      scheduled.push({ node: n, startMs, endMs, recentMs, isActive, isLiveAgent, bucket });
    });

    const schedByEpic = new Map();
    scheduled.forEach((row) => {
      const ep = row.node.epic_id || "EPIC";
      if (!schedByEpic.has(ep)) schedByEpic.set(ep, []);
      schedByEpic.get(ep).push(row);
    });
    const epicGroupMeta = Array.from(schedByEpic.entries()).map(([ep, rows]) => ({
      ep,
      epicNum: rows[0] ? (rows[0].node.epic_num || epicNumOf(rows[0].node) || 0) : 0,
      isLiveSwarm: swarmCtx.liveSwarmEpics.has(ep) || rows.some((r) => r.isLiveAgent),
      hasLiveAgent: rows.some((r) => r.isLiveAgent),
      hasActive: rows.some((r) => r.isActive),
      maxRecentMs: Math.max(...rows.map((r) => r.recentMs || 0)),
    }));
    epicGroupMeta.sort((a, b) => {
      if (a.isLiveSwarm !== b.isLiveSwarm) return b.isLiveSwarm ? 1 : -1;
      if (a.hasLiveAgent !== b.hasLiveAgent) return b.hasLiveAgent ? 1 : -1;
      if (a.hasActive !== b.hasActive) return b.hasActive ? 1 : -1;
      if (b.maxRecentMs !== a.maxRecentMs) return b.maxRecentMs - a.maxRecentMs;
      if (b.epicNum !== a.epicNum) return b.epicNum - a.epicNum;
      return NATURAL_COLLATOR.compare(b.ep, a.ep);
    });
    const orderedScheduled = [];
    epicGroupMeta.forEach((eg) => {
      const rows = schedByEpic.get(eg.ep) || [];
      rows.sort((a, b) => {
        const sa = _ganttStageRank(a.node.stage);
        const sb = _ganttStageRank(b.node.stage);
        if (sa !== sb) return sa - sb;
        if (a.startMs !== b.startMs) return a.startMs - b.startMs;
        const pa = a.node.priority == null ? 9999 : Number(a.node.priority);
        const pb = b.node.priority == null ? 9999 : Number(b.node.priority);
        if (pa !== pb) return pa - pb;
        return NATURAL_COLLATOR.compare(a.node.id, b.node.id);
      });
      orderedScheduled.push(...rows);
    });
    scheduled.length = 0;
    scheduled.push(...orderedScheduled);

    const isMultiEpic = schedByEpic.size > 1 || new Set(list.map((n) => n.epic_id || "EPIC")).size > 1;
    const LABEL_W = isMultiEpic ? 268 : 216;
    const TRACK_X = LABEL_W + 10;
    const TRACK_W = W - TRACK_X - 24;
    const HEADER_H = 44;
    const ROW_H = 30;
    const BAR_H = 18;

    const parts = [];
    let curY = HEADER_H;

    if (scheduled.length > 0) {
      const hasActive = scheduled.some((r) => r.isActive);
      let minMs = Math.min(...scheduled.map((r) => r.startMs));
      let maxMs = Math.max(...scheduled.map((r) => r.endMs));
      const includeNow = hasActive || (nowMs >= minMs && (nowMs - maxMs) < 90 * 86400000);
      if (includeNow) {
        maxMs = Math.max(maxMs, nowMs);
        minMs = Math.min(minMs, nowMs);
      }
      let span = Math.max(3600 * 1000, maxMs - minMs);
      const pad = span * 0.05;
      const domainMin = minMs - pad;
      const domainMax = maxMs + pad;
      const domainSpan = domainMax - domainMin;
      const timeToX = (ms) => TRACK_X + ((ms - domainMin) / domainSpan) * TRACK_W;

      // Axis ticks + gridlines
      const tickCount = 5;
      parts.push(`<rect x="${TRACK_X}" y="8" width="${TRACK_W}" height="${HEADER_H - 12}" rx="6" fill="var(--bg-elevated)" stroke="var(--border)" stroke-width="1" />`);
      const bodyHeight = scheduled.length * ROW_H;
      for (let t = 0; t <= tickCount; t += 1) {
        const frac = t / tickCount;
        const tMs = domainMin + frac * domainSpan;
        const tx = TRACK_X + frac * TRACK_W;
        const lbl = formatGanttAxisLabel(tMs, domainSpan);
        const anchor = t === 0 ? "start" : (t === tickCount ? "end" : "middle");
        const lx = t === 0 ? tx + 6 : (t === tickCount ? tx - 6 : tx);
        parts.push(`<line x1="${tx.toFixed(1)}" y1="${HEADER_H}" x2="${tx.toFixed(1)}" y2="${HEADER_H + bodyHeight}" stroke="var(--border)" stroke-width="1" stroke-dasharray="2 3" />`);
        parts.push(`<text x="${lx.toFixed(1)}" y="31" text-anchor="${anchor}" fill="var(--text-secondary)" font-size="10.5" font-family="var(--font-mono)">${esc(lbl)}</text>`);
      }

      const barRectByUid = new Map();
      const barParts = [];
      const edgeParts = [];
      scheduled.forEach((row, idx) => {
        const ry = curY + idx * ROW_H;
        const n = row.node;
        const col = progressMapNodeColor(n, colorMode);
        const isPresent = idx === 0;
        if (isPresent || idx % 2 === 1) {
          const rowFill = idx % 2 === 1 ? "var(--bg-elevated)" : "transparent";
          const rowOpacity = idx % 2 === 1 ? "0.55" : "1";
          const rowAttrs = [
            `class="pm-gantt-row${isPresent ? " pm-present-lane" : ""}"`,
            `data-pm-epic="${esc(n.epic_id)}"`,
            isPresent ? `data-pm-present="true"` : "",
            row.isLiveAgent ? `data-pm-active="true"` : "",
          ].filter(Boolean).join(" ");
          parts.push(`<rect ${rowAttrs} x="8" y="${ry}" width="${W - 16}" height="${ROW_H}" rx="4" fill="${rowFill}" opacity="${rowOpacity}" />`);
        }
        if (isMultiEpic) {
          const prefixTxt = `${n.epic_id} · ${n.id}`;
          const maxTitleLen = Math.max(8, 36 - prefixTxt.length);
          const titleShort = n.title.length > maxTitleLen ? n.title.slice(0, maxTitleLen - 1) + "…" : n.title;
          parts.push(`<text x="16" y="${ry + 19}" fill="var(--text-primary)" font-size="11" font-weight="600"><tspan font-family="var(--font-mono)" direction="ltr" unicode-bidi="isolate">${esc(prefixTxt)}</tspan><tspan fill="var(--text-secondary)"> · ${esc(titleShort)}</tspan></text>`);
        } else {
          const lblText = `${n.id} · ${n.title}`;
          const lblShort = lblText.length > 27 ? lblText.slice(0, 26) + "…" : lblText;
          parts.push(`<text x="16" y="${ry + 19}" fill="var(--text-primary)" font-size="11.5" font-weight="600">${esc(lblShort)}</text>`);
        }

        const bx = timeToX(row.startMs);
        const rawBw = timeToX(row.endMs) - bx;
        const bw = Math.max(14, rawBw);
        const clampedBx = Math.min(TRACK_X + TRACK_W - 14, Math.max(TRACK_X, bx));
        const clampedBw = Math.min(TRACK_X + TRACK_W - clampedBx, bw);
        const by = ry + (ROW_H - BAR_H) / 2;
        barRectByUid.set(n.uid, { x: clampedBx, y: by, w: clampedBw, h: BAR_H, cy: by + BAR_H / 2 });

        const displayAgent = resolveNodeDisplayAgent(n);
        const tipText = `${n.id} (${n.epic_id}) — ${n.title} [${statusLabel(n.effective_status)}]${displayAgent ? " · " + displayAgent : ""}`;
        const actorAttr = displayAgent ? ` data-actor="${esc(displayAgent)}"` : "";
        barParts.push(`<g class="pm-node pm-gantt-item" data-pm-uid="${esc(n.uid)}"${actorAttr} tabindex="0" role="button" aria-label="${esc(tipText)}">`);
        if (row.isActive && row.isLiveAgent) {
          barParts.push(`<rect class="pm-gantt-inflight" x="${clampedBx.toFixed(1)}" y="${by}" width="${clampedBw.toFixed(1)}" height="${BAR_H}" rx="5" fill="${col}" stroke="var(--claimed)" stroke-width="1.6" />`);
          barParts.push(`<circle class="pm-live-halo" cx="${(clampedBx + clampedBw).toFixed(1)}" cy="${(by + BAR_H / 2).toFixed(1)}" r="5" fill="${col}" stroke="#ffffff" stroke-width="1.5" />`);
        } else if (row.bucket === "held") {
          const heldFill = colorMode === "actor" ? col : "var(--warn)";
          barParts.push(`<rect class="pm-gantt-held" x="${clampedBx.toFixed(1)}" y="${by}" width="${clampedBw.toFixed(1)}" height="${BAR_H}" rx="5" fill="${heldFill}" fill-opacity="0.72" stroke="var(--warn)" stroke-width="1.4" stroke-dasharray="4 2" />`);
        } else if (row.bucket === "todo" || row.bucket === "ready") {
          barParts.push(`<rect x="${clampedBx.toFixed(1)}" y="${by}" width="${clampedBw.toFixed(1)}" height="${BAR_H}" rx="5" fill="${col}" fill-opacity="0.24" stroke="${col}" stroke-width="1.4" stroke-dasharray="${row.bucket === "todo" ? "3 2" : "none"}" />`);
        } else {
          barParts.push(`<rect x="${clampedBx.toFixed(1)}" y="${by}" width="${clampedBw.toFixed(1)}" height="${BAR_H}" rx="5" fill="${col}" />`);
        }
        const rawBarLabel = (colorMode === "actor" && displayAgent) ? `${n.id} · ${displayAgent}` : n.id;
        const maxChars = clampedBw >= 42 ? Math.max(3, Math.floor((clampedBw - 8) / 6.0)) : 0;
        if (clampedBw >= 42 && (colorMode !== "actor" || !displayAgent || rawBarLabel.length <= maxChars)) {
          const barTxtColor = (row.bucket === "todo" || row.bucket === "ready") ? "var(--text-primary)" : "#ffffff";
          const idTag = rawBarLabel.length > maxChars ? rawBarLabel.slice(0, Math.max(3, maxChars - 1)) + "…" : rawBarLabel;
          barParts.push(`<text x="${(clampedBx + 6).toFixed(1)}" y="${by + 12.5}" fill="${barTxtColor}" font-size="10" font-weight="700" font-family="var(--font-mono)">${esc(idTag)}</text>`);
        } else if (colorMode === "actor" && displayAgent) {
          const extLabel = clampedBw >= 42 ? `· ${displayAgent}` : rawBarLabel;
          const extPx = extLabel.length * 6.0 + 10;
          if (clampedBw >= 42) {
            const barTxtColor = (row.bucket === "todo" || row.bucket === "ready") ? "var(--text-primary)" : "#ffffff";
            const idTag = n.id.length > maxChars ? n.id.slice(0, Math.max(3, maxChars - 1)) + "…" : n.id;
            barParts.push(`<text x="${(clampedBx + 6).toFixed(1)}" y="${by + 12.5}" fill="${barTxtColor}" font-size="10" font-weight="700" font-family="var(--font-mono)">${esc(idTag)}</text>`);
          }
          if (clampedBx + clampedBw + extPx <= TRACK_X + TRACK_W) {
            const pillX = clampedBx + clampedBw + 4;
            barParts.push(`<rect x="${pillX.toFixed(1)}" y="${(by + 1).toFixed(1)}" width="${extPx.toFixed(1)}" height="${(BAR_H - 2).toFixed(1)}" rx="3" fill="var(--bg-surface)" fill-opacity="0.92" />`);
            barParts.push(`<text x="${(pillX + 4).toFixed(1)}" y="${by + 12.5}" fill="var(--text-secondary)" font-size="10" font-weight="600" font-family="var(--font-mono)">${esc(extLabel)}</text>`);
          } else if (clampedBx - extPx >= TRACK_X) {
            const pillX = clampedBx - extPx - 4;
            barParts.push(`<rect x="${pillX.toFixed(1)}" y="${(by + 1).toFixed(1)}" width="${extPx.toFixed(1)}" height="${(BAR_H - 2).toFixed(1)}" rx="3" fill="var(--bg-surface)" fill-opacity="0.92" />`);
            barParts.push(`<text x="${(clampedBx - 8).toFixed(1)}" y="${by + 12.5}" text-anchor="end" fill="var(--text-secondary)" font-size="10" font-weight="600" font-family="var(--font-mono)">${esc(extLabel)}</text>`);
          }
        }
        barParts.push(`</g>`);
      });

      // Orthogonal depends_on connectors drawn underneath bars and agent label pills
      (Array.isArray(edges) ? edges : []).forEach((e) => {
        if (e.rel && e.rel !== "depends_on") return;
        const pRect = barRectByUid.get(e.to); // prerequisite
        const dRect = barRectByUid.get(e.from); // dependent
        if (!pRect || !dRect) return;
        const sx = pRect.x + pRect.w;
        const sy = pRect.cy;
        const ex = dRect.x;
        const ey = dRect.cy;
        const isCrit = e.cross_epic;
        const stroke = isCrit ? "var(--warn)" : "var(--text-muted)";
        let pathD = "";
        if (ex >= sx + 10) {
          const mx = sx + (ex - sx) / 2;
          pathD = `M ${sx.toFixed(1)} ${sy.toFixed(1)} L ${mx.toFixed(1)} ${sy.toFixed(1)} L ${mx.toFixed(1)} ${ey.toFixed(1)} L ${ex.toFixed(1)} ${ey.toFixed(1)}`;
        } else {
          const stub = 10;
          const midY = sy < ey ? sy + ROW_H / 2 : sy - ROW_H / 2;
          pathD = `M ${sx.toFixed(1)} ${sy.toFixed(1)} L ${(sx + stub).toFixed(1)} ${sy.toFixed(1)} L ${(sx + stub).toFixed(1)} ${midY.toFixed(1)} L ${(ex - stub).toFixed(1)} ${midY.toFixed(1)} L ${(ex - stub).toFixed(1)} ${ey.toFixed(1)} L ${ex.toFixed(1)} ${ey.toFixed(1)}`;
        }
        edgeParts.push(`<path d="${pathD}" fill="none" stroke="${stroke}" stroke-width="1.3" stroke-opacity="0.72"${isCrit ? ' stroke-dasharray="4 3"' : ""} />`);
        edgeParts.push(`<polygon points="${ex.toFixed(1)},${ey.toFixed(1)} ${(ex - 5).toFixed(1)},${(ey - 3).toFixed(1)} ${(ex - 5).toFixed(1)},${(ey + 3).toFixed(1)}" fill="${stroke}" opacity="0.82" />`);
      });
      parts.push(...edgeParts, ...barParts);

      // Labeled vertical Now hairline
      if (includeNow && nowMs >= domainMin && nowMs <= domainMax) {
        const nowX = timeToX(nowMs);
        parts.push(`<line class="pm-gantt-now-line" data-gantt-now="true" data-now-x="${nowX.toFixed(1)}" x1="${nowX.toFixed(1)}" y1="16" x2="${nowX.toFixed(1)}" y2="${HEADER_H + bodyHeight}" stroke="var(--claimed)" stroke-width="1.6" stroke-dasharray="4 3" />`);
        parts.push(`<rect class="pm-gantt-now-badge" data-gantt-now-badge="true" x="${(nowX - 18).toFixed(1)}" y="1" width="36" height="15" rx="7.5" fill="var(--claimed)" />`);
        parts.push(`<text x="${nowX.toFixed(1)}" y="11.5" text-anchor="middle" fill="#ffffff" font-size="9" font-weight="800">${esc(t("progress_map.now_label"))}</text>`);
      }

      curY += bodyHeight + 12;
    } else {
      parts.push(`<rect x="12" y="10" width="${W - 24}" height="32" rx="8" fill="var(--bg-elevated)" stroke="var(--border)" />`);
      parts.push(`<text x="${W / 2}" y="30" text-anchor="middle" fill="var(--text-secondary)" font-size="12">${esc(t("progress_map.no_timestamps_note", { count: unscheduled.length }))}</text>`);
      curY = 54;
    }

    // Explicit Unscheduled (no timestamps) lane
    if (unscheduled.length > 0) {
      const CHIP_W = 112;
      const CHIP_H = 24;
      const CHIP_GAP = 8;
      const CHIPS_PER_ROW = Math.floor((W - 44 + CHIP_GAP) / (CHIP_W + CHIP_GAP));
      const uRows = Math.max(1, Math.ceil(unscheduled.length / CHIPS_PER_ROW));
      const laneH = 38 + uRows * (CHIP_H + CHIP_GAP) + 8;

      parts.push(`<rect x="12" y="${curY}" width="${W - 24}" height="${laneH}" rx="10" fill="var(--bg-subtle)" stroke="var(--border-strong)" stroke-dasharray="5 4" />`);
      const unitWord = unscheduled.length === 1 ? t("common.card_singular") : t("common.card_plural");
      parts.push(`<text x="24" y="${curY + 22}" fill="var(--text-secondary)" font-size="12" font-weight="700">${esc(t("progress_map.unscheduled_lane", { count: unscheduled.length, unit: unitWord }))}</text>`);

      const chipStartY = curY + 34;
      unscheduled.forEach((n, idx) => {
        const colIdx = idx % CHIPS_PER_ROW;
        const rowIdx = Math.floor(idx / CHIPS_PER_ROW);
        const cx = 24 + colIdx * (CHIP_W + CHIP_GAP);
        const cy = chipStartY + rowIdx * (CHIP_H + CHIP_GAP);
        const col = progressMapNodeColor(n, colorMode);
        const displayAgent = resolveNodeDisplayAgent(n);
        const chipLbl = n.id.length > 13 ? n.id.slice(0, 12) + "…" : n.id;
        const tipText = `${n.id} (${n.epic_id}) — ${n.title} [${statusLabel(n.effective_status)}]${displayAgent ? " · " + displayAgent : ""} · ${t("progress_map.unscheduled_short")}`;
        const actorAttr = displayAgent ? ` data-actor="${esc(displayAgent)}"` : "";
        parts.push(`<g class="pm-node pm-unscheduled-chip" data-pm-uid="${esc(n.uid)}"${actorAttr} tabindex="0" role="button" aria-label="${esc(tipText)}">`);
        parts.push(`<rect x="${cx}" y="${cy}" width="${CHIP_W}" height="${CHIP_H}" rx="6" fill="var(--bg-surface)" stroke="${col}" stroke-width="1.5" />`);
        parts.push(`<circle cx="${cx + 12}" cy="${cy + CHIP_H / 2}" r="4" fill="${col}" />`);
        parts.push(`<text x="${cx + 22}" y="${cy + 15.5}" fill="var(--text-primary)" font-size="10.5" font-weight="700" font-family="var(--font-mono)">${esc(chipLbl)}</text>`);
        parts.push(`</g>`);
      });

      curY += laneH + 10;
    }

    const H = Math.max(140, curY + 8);
    return `<svg id="pmSvg" class="pm-svg pm-svg-gantt" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="${esc(t("progress_map.gantt_aria"))}">${parts.join("")}</svg>`;
  }

  function renderProgressMapLegendHtml(nodes, colorMode) {
    if (isActorColorMode(colorMode)) {
      const actors = new Map();
      let unassignedCount = 0;
      (Array.isArray(nodes) ? nodes : []).forEach((n) => {
        const a = resolveNodeDisplayAgent(n);
        if (!a) {
          unassignedCount += 1;
        } else {
          actors.set(a, (actors.get(a) || 0) + 1);
        }
      });
      const items = Array.from(actors.entries())
        .sort((a, b) => b[1] - a[1] || NATURAL_COLLATOR.compare(a[0], b[0]))
        .map(([actor, cnt]) => `<span class="pm-legend-item"><span class="legend-dot" style="background:${getActorColorVar(actor)}"></span>${esc(actor)} <span class="pm-legend-cnt">(${cnt})</span></span>`);
      if (unassignedCount > 0 || !items.length) {
        items.push(`<span class="pm-legend-item"><span class="legend-dot" style="background:var(--text-muted)"></span>${esc(t("common.unassigned"))} <span class="pm-legend-cnt">(${unassignedCount})</span></span>`);
      }
      return items.join("");
    }
    return [
      `<span class="pm-legend-item"><span class="legend-dot" style="background:var(--ok)"></span>${esc(t("status.done"))}</span>`,
      `<span class="pm-legend-item"><span class="legend-dot pm-dot-live" style="background:var(--claimed)"></span>${esc(t("progress_map.legend_claimed"))}</span>`,
      `<span class="pm-legend-item"><span class="legend-dot" style="background:var(--accent)"></span>${esc(t("status.ready"))}</span>`,
      `<span class="pm-legend-item"><span class="legend-dot" style="background:var(--danger)"></span>${esc(t("status.blocked"))}</span>`,
      `<span class="pm-legend-item"><span class="legend-dot" style="background:var(--warn)"></span>${esc(t("progress_map.legend_held_crit"))}</span>`,
      `<span class="pm-legend-item"><span class="legend-dot pm-dot-dashed"></span>${esc(t("progress_map.legend_todo_wait"))}</span>`,
    ].join("");
  }

  function buildEmbedSnippets(opts) {
    const o = opts || {};
    const mode = ["subway", "grid", "gantt"].includes(o.mode) ? o.mode : "subway";
    const color = ["status", "actor"].includes(o.color) ? o.color : "status";
    const theme = ["auto", "light", "dark"].includes(o.theme) ? o.theme : "auto";
    const baseUrl = sanitizeEmbedBaseUrl(o.baseUrl);
    const applyCheck = validateEmbedHttpsUrl(o.applyUrl);
    const safeApply = !applyCheck.empty && applyCheck.valid ? applyCheck.url : "";

    const queryParts = [
      `mode=${encodeURIComponent(mode)}`,
      `color=${encodeURIComponent(color)}`,
      `theme=${encodeURIComponent(theme)}`,
    ];
    if (safeApply) {
      queryParts.push(`apply=${encodeURIComponent(safeApply)}`);
    }
    const iframeSrc = `${baseUrl}/embed.html?${queryParts.join("&")}`;
    const iframeHtml = [
      `<iframe`,
      `  src="${esc(iframeSrc)}"`,
      `  title="EOS Live Progress Map"`,
      `  width="100%"`,
      `  height="540"`,
      `  style="border:0;border-radius:12px;"`,
      `  loading="lazy"`,
      `></iframe>`,
    ].join("\n");

    const widgetAttrs = [
      `  src="${esc(baseUrl)}/public-status.json"`,
      `  mode="${esc(mode)}"`,
      `  color="${esc(color)}"`,
      `  theme="${esc(theme)}"`,
    ];
    if (safeApply) {
      widgetAttrs.push(`  apply-url="${esc(safeApply)}"`);
    }
    const widgetHtml = [
      `<script src="${esc(baseUrl)}/eos-widget.js"><` + `/script>`,
      `<eos-progress-map`,
      ...widgetAttrs,
      `></eos-progress-map>`,
    ].join("\n");

    const workflowYaml = [
      `name: Refresh EOS Public Progress Map`,
      `on:`,
      `  push:`,
      `    branches: [main]`,
      `  schedule:`,
      `    - cron: "*/30 * * * *"`,
      `  workflow_dispatch:`,
      `jobs:`,
      `  export-public:`,
      `    runs-on: ubuntu-latest`,
      `    permissions:`,
      `      contents: write`,
      `    steps:`,
      `      - uses: actions/checkout@v4`,
      `      - uses: actions/setup-python@v5`,
      `        with:`,
      `          python-version: "3.11"`,
      `      - run: pip install pyyaml`,
      `      - run: python3 eos/epic.py site export-public --out docs/public --with-embed`,
      `      - run: |`,
      `          git config user.name "github-actions[bot]"`,
      `          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"`,
      `          git add docs/public`,
      `          git diff --cached --quiet || (git commit -m "chore: refresh EOS public progress map" && git push)`,
    ].join("\n");

    return {
      iframeSrc,
      iframeHtml,
      widgetHtml,
      workflowYaml,
      applyValidation: applyCheck,
    };
  }

  const PR_PROOF_LOCAL_CMD = "python3 eos/epic.py check-pr --strict";
  const PR_PROOF_WORKFLOW_SNIPPET = [
    "name: Verified by EOS",
    "on:",
    "  pull_request:",
    "    types: [opened, synchronize, reopened]",
    "  push:",
    "    branches: [main]",
    "permissions:",
    "  contents: read",
    "  pull-requests: write",
    "  checks: write",
    "jobs:",
    "  eos-proof:",
    "    uses: novaspivack/eos/.github/workflows/eos-pr-proof-reusable.yml@v1",
  ].join("\n");

  function getProofReadinessData(snap) {
    const s = snap || SNAP || {};
    const ghPr = s.modules && s.modules.github_bridge && s.modules.github_bridge.proof_readiness;
    const raw = (ghPr && typeof ghPr === "object") ? ghPr : (s.proof_readiness && typeof s.proof_readiness === "object" ? s.proof_readiness : {});
    return {
      total_cards: Number(raw.total_cards || 0),
      done_cards: Number(raw.done_cards || 0),
      ready_cards: Number(raw.ready_cards || 0),
      blocked_cards: Number(raw.blocked_cards || 0),
      missing_receipts: Number(raw.missing_receipts || 0),
      stale_or_invalid_receipts: Number(raw.stale_or_invalid_receipts || 0),
      cross_model_cards: Number(raw.cross_model_cards || 0),
      self_audit_cards: Number(raw.self_audit_cards || 0),
      config: (raw.config && typeof raw.config === "object") ? raw.config : {},
      cards: Array.isArray(raw.cards) ? raw.cards : [],
    };
  }

  function findCardProofReadiness(snap, item) {
    if (!item || !item.id) return null;
    const pr = getProofReadinessData(snap);
    const epName = String(item.epic_id || "").trim();
    return pr.cards.find((c) => c && c.id === item.id && (!epName || !c.epic || c.epic === epName)) || null;
  }

  function classifyCardProofReadiness(cardRow, proofCfg) {
    const row = cardRow || {};
    const cfg = proofCfg || {};
    const issues = Array.isArray(row.issues) ? row.issues : [];
    const reqCrossModel = Boolean(cfg.require_cross_model);
    let code = "not_done";
    let pillClass = "pill-todo";
    let label = t("proof.status_not_done");

    if (issues.includes("protected_path") || row.protected_path_touched) {
      code = "protected_path";
      pillClass = "pill-danger";
      label = t("proof.status_protected_path");
    } else if (
      issues.includes("missing_verify_receipt") ||
      issues.includes("invalid_or_unhashed_receipt") ||
      !row.has_valid_receipt ||
      !row.hash_matches
    ) {
      code = "missing_receipt";
      pillClass = "pill-danger";
      label = t("proof.status_missing_receipt");
    } else if (reqCrossModel && !row.cross_model_distinct) {
      code = "needs_cross_model";
      pillClass = "pill-warn";
      label = t("proof.status_needs_cross_model");
    } else if (!row.has_owns_paths || issues.includes("empty_owns_paths")) {
      code = "unowned_diff";
      pillClass = "pill-warn";
      label = t("proof.status_unowned_diff");
    } else if (row.proof_ready) {
      code = "pass";
      pillClass = "pill-ready";
      label = t("proof.status_pass");
    }

    return {
      code,
      pillClass,
      label,
      sameModelNotice: Boolean(row.same_model_self_audit),
    };
  }

  function renderProofSetupSnippetsHtml() {
    return `
      <div class="proof-snippet-block">
        <div class="proof-snippet-head">
          <span class="meta-cell-label">${esc(t("proof.local_cli_heading"))}</span>
          <button type="button" class="btn btn-sm" data-copy-text="${esc(PR_PROOF_LOCAL_CMD)}">${esc(t("proof.copy_cli_btn"))}</button>
        </div>
        <div class="proof-cmd-row" dir="ltr">
          <code class="proof-cmd-code" dir="ltr">${esc(PR_PROOF_LOCAL_CMD)}</code>
        </div>
      </div>
      <div class="proof-snippet-block">
        <div class="proof-snippet-head">
          <span class="meta-cell-label">${esc(t("proof.action_yaml_heading"))}</span>
          <button type="button" class="btn btn-sm" data-copy-text="${esc(PR_PROOF_WORKFLOW_SNIPPET)}">${esc(t("proof.copy_yaml_btn"))}</button>
        </div>
        <pre class="module-json-pre proof-snippet-code" dir="ltr"><code dir="ltr">${esc(PR_PROOF_WORKFLOW_SNIPPET)}</code></pre>
      </div>
    `;
  }

  function renderProofReadinessCardPanelHtml(it, snap) {
    const row = findCardProofReadiness(snap, it);
    if (!row) return "";
    const pr = getProofReadinessData(snap);
    const cls = classifyCardProofReadiness(row, pr.config);
    const checks = [
      {
        label: t("proof.check_receipt"),
        ok: Boolean(row.has_valid_receipt),
        val: row.has_valid_receipt ? t("proof.val_ok") : t("proof.val_missing"),
      },
      {
        label: t("proof.check_sha256"),
        ok: Boolean(row.hash_matches),
        val: row.hash_matches ? t("proof.val_ok") : t("proof.val_missing"),
      },
      {
        label: t("proof.check_owns_paths"),
        ok: Boolean(row.has_owns_paths),
        val: row.has_owns_paths ? t("proof.val_ok") : t("proof.val_missing"),
      },
      {
        label: t("proof.check_cross_model"),
        ok: Boolean(row.cross_model_distinct),
        val: row.cross_model_distinct
          ? t("proof.check_cross_model_ok", { summary: "writer != auditor" })
          : pr.config && pr.config.require_cross_model
          ? t("proof.val_required")
          : t("proof.val_pending"),
      },
    ];
    const selfAuditHtml = cls.sameModelNotice
      ? `<div class="proof-notice-banner">⚠ <strong>${esc(t("proof.same_model_notice"))}</strong> — ${esc(t("proof.same_model_notice_desc"))}</div>`
      : "";
    return `
      <details class="dirty-diff-panel proof-readiness-panel" id="inspProofReadinessDetails">
        <summary class="dirty-diff-summary">
          <span class="dirty-diff-summary-left">
            <span class="dirty-diff-summary-caret" aria-hidden="true">▸</span>
            <span>🛡 ${esc(t("proof.readiness_title"))}</span>
          </span>
          <span class="proof-summary-pills">
            ${cls.sameModelNotice ? `<span class="pill pill-deferred">${esc(t("proof.same_model_notice"))}</span>` : ""}
            <span class="pill ${esc(cls.pillClass)}">${esc(cls.label)}</span>
          </span>
        </summary>
        <div class="dirty-diff-body proof-readiness-body">
          <div class="proof-checks-row">
            ${checks.map((c) => `<span class="pill ${c.ok ? "pill-ready" : "pill-todo"}">${esc(c.label)}: ${esc(c.val)}</span>`).join("")}
          </div>
          ${selfAuditHtml}
          ${renderProofSetupSnippetsHtml()}
        </div>
      </details>
    `;
  }

  function buildReplayDownloadUrl(opts) {
    const o = opts || {};
    const fmt = o.format === "svg" ? "svg" : "html";
    const theme = ["auto", "light", "dark"].includes(o.theme) ? o.theme : "auto";
    const epic = o.epic && o.epic !== "all" ? String(o.epic) : "all";
    const includeCost = o.includeCost ? "1" : "0";
    const baseApi = RUNTIME.replay_download_api || "/api/replay/download";
    const qs = new URLSearchParams({
      format: fmt,
      epic,
      theme,
      include_cost: includeCost,
    });
    if (o.download) qs.set("download", "1");
    return `${baseApi}?${qs.toString()}`;
  }

  function openReplayModal(defaults) {
    if (!_HAS_DOCUMENT) return;
    let dlg = document.getElementById("replayExportDialog");
    if (!dlg) {
      dlg = document.createElement("dialog");
      dlg.id = "replayExportDialog";
      dlg.className = "inspector-dialog replay-dialog";
      dlg.setAttribute("closedby", "any");
      dlg.setAttribute("aria-labelledby", "replayDialogTitle");
      dlg.innerHTML = `
        <div class="inspector-header">
          <div>
            <div class="k-card-meta"><span class="pill pill-mono">${esc(t("replay.badge_zero_cdn"))}</span> <span class="pill">${esc(t("replay.badge_public_safe"))}</span></div>
            <h1 class="inspector-title" id="replayDialogTitle">${esc(t("replay.modal_title"))}</h1>
          </div>
          <form method="dialog">
            <button type="submit" class="btn btn-sm" aria-label="${esc(t("replay.close_aria"))}">${esc(t("common.close"))}</button>
          </form>
        </div>
        <div class="inspector-body" id="replayDialogBody"></div>
      `;
      document.body.appendChild(dlg);
      if (typeof dlg.showModal !== "function") {
        dlg.addEventListener("click", (ev) => {
          if (ev.target === dlg) dlg.removeAttribute("open");
        });
      }
    }

    const d = defaults || {};
    const body = document.getElementById("replayDialogBody");
    const epics = (Array.isArray(SNAP && SNAP.epics) ? SNAP.epics : []).filter(
      (ep) => ep && ep.id && !ep.private && String(ep.category || "").toLowerCase() !== "ops"
    );
    const defaultEpic = d.epic && epics.some((ep) => ep.id === d.epic) ? d.epic : "all";
    const epicOpts = [
      `<option value="all" ${defaultEpic === "all" ? "selected" : ""}>${esc(t("replay.scope_all_public"))}</option>`,
      ...epics.map(
        (ep) => `<option value="${esc(ep.id)}" ${defaultEpic === ep.id ? "selected" : ""}>${esc(ep.id)}${ep.title ? " — " + esc(ep.title) : ""}</option>`
      ),
    ].join("");

    let activePreviewBlobUrl = null;
    const revokePreviewUrl = () => {
      if (activePreviewBlobUrl && typeof URL !== "undefined" && typeof URL.revokeObjectURL === "function") {
        try {
          URL.revokeObjectURL(activePreviewBlobUrl);
        } catch (_err) {}
      }
      activePreviewBlobUrl = null;
    };

    if (body) {
      const hasLive = Boolean(RUNTIME.replay_download_api);
      const hasWrite = Boolean(RUNTIME.writable && RUNTIME.replay_export_api);
      body.innerHTML = `
        <p class="replay-modal-desc">${esc(t("replay.modal_desc"))}</p>
        <div class="replay-options-grid">
          <label>
            <div class="meta-cell-label">${esc(t("replay.scope_label"))}</div>
            <select id="replayOptEpic">${epicOpts}</select>
          </label>
          <label>
            <div class="meta-cell-label">${esc(t("replay.theme_label"))}</div>
            <select id="replayOptTheme">
              <option value="auto" selected>${esc(t("embed.theme_auto"))}</option>
              <option value="light">${esc(t("embed.theme_light"))}</option>
              <option value="dark">${esc(t("embed.theme_dark"))}</option>
            </select>
          </label>
          <label class="replay-cost-toggle">
            <input type="checkbox" id="replayOptIncludeCost">
            <span>${esc(t("replay.include_cost_label"))}</span>
          </label>
        </div>

        <div class="replay-preview-section">
          <div class="meta-cell-label">${esc(t("replay.preview_heading"))}</div>
          <div class="replay-preview-box" id="replayPreviewBox"></div>
        </div>

        <div class="replay-actions-bar">
          <button type="button" class="btn btn-primary" id="replayDownloadHtmlBtn" ${hasLive ? "" : "disabled"}>${esc(t("replay.download_html_btn"))}</button>
          <button type="button" class="btn" id="replayDownloadSvgBtn" ${hasLive ? "" : "disabled"}>${esc(t("replay.download_svg_btn"))}</button>
          ${hasWrite ? `<button type="button" class="btn" id="replaySaveRepoBtn">${esc(t("replay.save_repo_btn"))}</button>` : ""}
        </div>
      `;

      const epicSel = document.getElementById("replayOptEpic");
      const themeSel = document.getElementById("replayOptTheme");
      const costChk = document.getElementById("replayOptIncludeCost");
      const previewBox = document.getElementById("replayPreviewBox");

      const currentOpts = () => ({
        epic: epicSel ? epicSel.value : "all",
        theme: themeSel ? themeSel.value : "auto",
        includeCost: Boolean(costChk && costChk.checked),
      });

      let previewSeq = 0;
      const refreshPreview = async () => {
        if (!previewBox) return;
        while (previewBox.firstChild) previewBox.removeChild(previewBox.firstChild);
        revokePreviewUrl();
        if (!hasLive) {
          const note = document.createElement("div");
          note.className = "dirty-diff-banner is-warn";
          note.textContent = t("replay.live_required_note");
          previewBox.appendChild(note);
          return;
        }
        const loading = document.createElement("div");
        loading.className = "replay-preview-loading";
        loading.textContent = t("replay.preview_loading");
        previewBox.appendChild(loading);
        const mySeq = ++previewSeq;
        try {
          const svgUrl = buildReplayDownloadUrl({ ...currentOpts(), format: "svg" });
          const res = await fetch(svgUrl, { cache: "no-store" });
          if (mySeq !== previewSeq) return;
          if (!res.ok) throw new Error(`HTTP ${res.status}`);
          const svgText = await res.text();
          if (mySeq !== previewSeq) return;
          while (previewBox.firstChild) previewBox.removeChild(previewBox.firstChild);
          const img = document.createElement("img");
          img.id = "replaySvgPreviewImg";
          img.className = "replay-preview-img";
          img.alt = t("replay.preview_alt");
          if (typeof URL !== "undefined" && typeof URL.createObjectURL === "function" && typeof Blob !== "undefined") {
            activePreviewBlobUrl = URL.createObjectURL(new Blob([svgText], { type: "image/svg+xml;charset=utf-8" }));
            img.src = activePreviewBlobUrl;
          } else {
            img.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svgText)}`;
          }
          previewBox.appendChild(img);
        } catch (_err) {
          if (mySeq !== previewSeq) return;
          while (previewBox.firstChild) previewBox.removeChild(previewBox.firstChild);
          const errBanner = document.createElement("div");
          errBanner.className = "dirty-diff-banner is-danger";
          errBanner.textContent = t("replay.export_failed");
          previewBox.appendChild(errBanner);
        }
      };

      const downloadArtifact = async (fmt) => {
        if (!hasLive) return;
        const opts = currentOpts();
        const url = buildReplayDownloadUrl({ ...opts, format: fmt, download: true });
        const slug = opts.epic && opts.epic !== "all" ? opts.epic : "all";
        const fname = `eos-replay-${slug}.${fmt}`;
        try {
          const res = await fetch(url, { cache: "no-store" });
          if (!res.ok) throw new Error(`HTTP ${res.status}`);
          const text = await res.text();
          const mime = fmt === "svg" ? "image/svg+xml;charset=utf-8" : "text/html;charset=utf-8";
          downloadTextFile(text, fname, mime);
          showToast(t("replay.downloaded_toast", { file: fname }), "ok");
        } catch (_err) {
          showToast(t("replay.export_failed"), "error");
        }
      };

      if (epicSel) epicSel.addEventListener("change", refreshPreview);
      if (themeSel) themeSel.addEventListener("change", refreshPreview);
      if (costChk) costChk.addEventListener("change", refreshPreview);

      const dlHtmlBtn = document.getElementById("replayDownloadHtmlBtn");
      if (dlHtmlBtn) dlHtmlBtn.addEventListener("click", () => downloadArtifact("html"));
      const dlSvgBtn = document.getElementById("replayDownloadSvgBtn");
      if (dlSvgBtn) dlSvgBtn.addEventListener("click", () => downloadArtifact("svg"));

      const saveBtn = document.getElementById("replaySaveRepoBtn");
      if (saveBtn && hasWrite) {
        saveBtn.addEventListener("click", async () => {
          const opts = currentOpts();
          saveBtn.disabled = true;
          try {
            const res = await fetch(RUNTIME.replay_export_api, {
              method: "POST",
              headers: {
                "Content-Type": "application/json",
                ...(RUNTIME.csrf_token ? { "X-EOS-CSRF": RUNTIME.csrf_token } : {}),
              },
              body: JSON.stringify({
                format: "html",
                epic: opts.epic,
                theme: opts.theme,
                include_cost: opts.includeCost,
              }),
            });
            const data = await res.json();
            if (!res.ok || !data.ok) throw new Error(data.message || "export_failed");
            showToast(t("replay.saved_repo_toast", { path: data.path, bytes: data.bytes }), "ok");
          } catch (_err) {
            showToast(t("replay.export_failed"), "error");
          } finally {
            saveBtn.disabled = false;
          }
        });
      }

      refreshPreview();
    }

    if (typeof dlg.showModal === "function") {
      if (!dlg.open) dlg.showModal();
    } else {
      dlg.setAttribute("open", "");
    }
  }

  function openEmbedCodeDialog(defaults) {
    if (!_HAS_DOCUMENT) return;
    let dlg = document.getElementById("embedCodeDialog");
    if (!dlg) {
      dlg = document.createElement("dialog");
      dlg.id = "embedCodeDialog";
      dlg.className = "inspector-dialog embed-dialog";
      dlg.setAttribute("closedby", "any");
      dlg.setAttribute("aria-labelledby", "embedDialogTitle");
      dlg.innerHTML = `
        <div class="inspector-header">
          <div>
            <div class="k-card-meta"><span class="pill pill-mono">${esc(t("embed.badge_zero_cdn"))}</span> <span class="pill">${esc(t("embed.badge_public_export"))}</span></div>
            <h1 class="inspector-title" id="embedDialogTitle">${esc(t("embed.title"))}</h1>
          </div>
          <form method="dialog">
            <button type="submit" class="btn btn-sm" aria-label="${esc(t("embed.close_aria"))}">${esc(t("common.close"))}</button>
          </form>
        </div>
        <div class="inspector-body" id="embedDialogBody"></div>
      `;
      document.body.appendChild(dlg);
      if (typeof dlg.showModal !== "function") {
        dlg.addEventListener("click", (ev) => {
          if (ev.target === dlg) dlg.removeAttribute("open");
        });
      }
    }

    const d = defaults || {};
    const body = document.getElementById("embedDialogBody");
    if (body) {
      body.innerHTML = `
        <p style="margin-top:0;font-size:13px;color:var(--text-secondary)">
          ${esc(t("embed.intro_prefix"))} <code>epic.py site export-public --with-embed</code>.
        </p>
        <div class="embed-options-grid">
          <label>
            <div class="meta-cell-label">${esc(t("embed.mode_label"))}</div>
            <select id="embedOptMode">
              <option value="subway" ${d.mode === "subway" ? "selected" : ""}>${esc(t("progress_map.subway"))}</option>
              <option value="grid" ${d.mode === "grid" ? "selected" : ""}>${esc(t("progress_map.grid"))}</option>
              <option value="gantt" ${d.mode === "gantt" ? "selected" : ""}>${esc(t("progress_map.gantt"))}</option>
            </select>
          </label>
          <label>
            <div class="meta-cell-label">${esc(t("embed.color_mode_label"))}</div>
            <select id="embedOptColor">
              <option value="status" ${d.color === "status" ? "selected" : ""}>${esc(t("embed.color_status"))}</option>
              <option value="actor" ${d.color === "actor" ? "selected" : ""}>${esc(t("embed.color_actor"))}</option>
            </select>
          </label>
          <label>
            <div class="meta-cell-label">${esc(t("embed.theme_label"))}</div>
            <select id="embedOptTheme">
              <option value="auto" selected>${esc(t("embed.theme_auto"))}</option>
              <option value="light">${esc(t("embed.theme_light"))}</option>
              <option value="dark">${esc(t("embed.theme_dark"))}</option>
            </select>
          </label>
          <label>
            <div class="meta-cell-label">${esc(t("embed.base_url_label"))}</div>
            <input id="embedOptBaseUrl" type="url" value="https://example.org/eos-public" placeholder="https://example.org/eos-public">
          </label>
          <label class="embed-opt-wide">
            <div class="meta-cell-label">${esc(t("embed.apply_url_label"))} (<code>https://</code>)</div>
            <input id="embedOptApplyUrl" type="url" value="" placeholder="https://example.org/join-swarm">
            <div id="embedApplyWarn" class="embed-validation-warn" role="alert" hidden></div>
          </label>
        </div>

        <div class="embed-snippet-section">
          <div class="embed-snippet-head">
            <strong>${esc(t("embed.iframe_heading"))} (<code>embed.html</code>)</strong>
            <button type="button" class="btn btn-sm btn-primary" data-embed-copy="iframe">${esc(t("embed.copy_iframe"))}</button>
          </div>
          <pre class="module-json-pre embed-code-block"><code id="embedCodeIframe"></code></pre>
        </div>

        <div class="embed-snippet-section">
          <div class="embed-snippet-head">
            <strong>${esc(t("embed.widget_heading"))} (<code>&lt;eos-progress-map&gt;</code> + <code>eos-widget.js</code>)</strong>
            <button type="button" class="btn btn-sm btn-primary" data-embed-copy="widget">${esc(t("embed.copy_widget"))}</button>
          </div>
          <pre class="module-json-pre embed-code-block"><code id="embedCodeWidget"></code></pre>
        </div>

        <div class="embed-snippet-section">
          <div class="embed-snippet-head">
            <strong>${esc(t("embed.workflow_heading"))} (<code>.github/workflows/eos-public.yml</code>)</strong>
            <button type="button" class="btn btn-sm btn-primary" data-embed-copy="workflow">${esc(t("embed.copy_workflow"))}</button>
          </div>
          <pre class="module-json-pre embed-code-block"><code id="embedCodeWorkflow"></code></pre>
        </div>
      `;

      let latestSnippets = null;
      const syncSnippets = () => {
        const modeEl = document.getElementById("embedOptMode");
        const colorEl = document.getElementById("embedOptColor");
        const themeEl = document.getElementById("embedOptTheme");
        const baseEl = document.getElementById("embedOptBaseUrl");
        const applyEl = document.getElementById("embedOptApplyUrl");
        const warnEl = document.getElementById("embedApplyWarn");
        latestSnippets = buildEmbedSnippets({
          mode: modeEl ? modeEl.value : "subway",
          color: colorEl ? colorEl.value : "status",
          theme: themeEl ? themeEl.value : "auto",
          baseUrl: baseEl ? baseEl.value : "",
          applyUrl: applyEl ? applyEl.value : "",
        });
        if (warnEl) {
          if (!latestSnippets.applyValidation.valid) {
            warnEl.textContent = latestSnippets.applyValidation.error;
            warnEl.hidden = false;
          } else {
            warnEl.textContent = "";
            warnEl.hidden = true;
          }
        }
        const ifCode = document.getElementById("embedCodeIframe");
        const wCode = document.getElementById("embedCodeWidget");
        const wfCode = document.getElementById("embedCodeWorkflow");
        if (ifCode) ifCode.textContent = latestSnippets.iframeHtml;
        if (wCode) wCode.textContent = latestSnippets.widgetHtml;
        if (wfCode) wfCode.textContent = latestSnippets.workflowYaml;
      };

      ["embedOptMode", "embedOptColor", "embedOptTheme", "embedOptBaseUrl", "embedOptApplyUrl"].forEach((id) => {
        const inp = document.getElementById(id);
        if (inp) {
          inp.addEventListener("input", syncSnippets);
          inp.addEventListener("change", syncSnippets);
        }
      });

      body.querySelectorAll("[data-embed-copy]").forEach((btn) => {
        btn.addEventListener("click", () => {
          if (!latestSnippets) syncSnippets();
          const kind = btn.dataset.embedCopy;
          const txt = kind === "iframe"
            ? latestSnippets.iframeHtml
            : kind === "widget"
            ? latestSnippets.widgetHtml
            : latestSnippets.workflowYaml;
          if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(txt).then(() => {
              showToast(t("embed.toast_copied", { kind }), "ok");
            }).catch(() => {
              showToast(t("embed.toast_clipboard_unavailable"), "warn");
            });
          } else {
            showToast(t("embed.toast_clipboard_unavailable"), "warn");
          }
        });
      });

      syncSnippets();
    }

    if (typeof dlg.showModal === "function") {
      if (!dlg.open) dlg.showModal();
    } else {
      dlg.setAttribute("open", "");
    }
  }

  function ensurePmFloatingTooltip() {
    if (!_HAS_DOCUMENT) return null;
    let tip = document.getElementById("pmFloatingTooltip");
    if (!tip) {
      tip = document.createElement("div");
      tip.id = "pmFloatingTooltip";
      tip.className = "pm-tooltip";
      tip.setAttribute("role", "tooltip");
      tip.hidden = true;
      document.body.appendChild(tip);
    }
    return tip;
  }

  function positionPmTooltip(tip, clientX, clientY) {
    if (!tip || !_HAS_WINDOW) return;
    const vw = window.innerWidth || 1280;
    const vh = window.innerHeight || 800;
    const rect = tip.getBoundingClientRect();
    const tw = Math.max(180, rect.width || 240);
    const th = Math.max(60, rect.height || 90);
    let left = clientX + 14;
    let top = clientY + 14;
    if (left + tw + 12 > vw) left = Math.max(12, clientX - tw - 14);
    if (top + th + 12 > vh) top = Math.max(12, clientY - th - 14);
    tip.style.left = `${Math.round(left)}px`;
    tip.style.top = `${Math.round(top)}px`;
  }

  function formatPresentEpicTooltip(presentInfo, epics) {
    if (!presentInfo || !presentInfo.epicId || presentInfo.epicId === "all") return "";
    const meta = (Array.isArray(epics) ? epics : []).find((e) => e && e.id === presentInfo.epicId);
    const tsRaw = (meta && (meta.updated_at || meta.last_checkpoint)) || "";
    const tsText = tsRaw
      ? formatTimestamp(tsRaw) || tsRaw
      : presentInfo.updatedMs
      ? new Date(presentInfo.updatedMs).toISOString().slice(0, 16).replace("T", " ") + " UTC"
      : "";
    const prefix = presentInfo.mode === "active"
      ? t("progress_map.tooltip_active_prefix")
      : t("progress_map.tooltip_recent_prefix");
    return `${prefix}: ${presentInfo.epicId}${tsText ? " (" + tsText + ")" : ""}`;
  }

  function renderProgressMap(host, snap, helpers) {
    if (!host) return false;
    const s = snap || SNAP || {};
    const h = helpers || {};
    const inspectFn = typeof h.openItemInspector === "function" ? h.openItemInspector : openItemInspector;
    const data = buildProgressMapData(s);
    const allNodes = data.nodes;
    const allEdges = data.edges;

    // Auto-hide completely (0 visual clutter) when total cards == 0
    if (!allNodes.length) {
      host.innerHTML = "";
      host.hidden = true;
      return false;
    }
    host.hidden = false;

    const epics = Array.isArray(s.epics) ? s.epics : [];
    const epicMetaById = new Map(epics.map((e) => [e.id, e]));
    const epicIdsInMap = Array.from(new Set(allNodes.map((n) => n.epic_id))).sort((a, b) => {
      const na = epicNumOf(epicMetaById.get(a) || { id: a });
      const nb = epicNumOf(epicMetaById.get(b) || { id: b });
      if (nb !== na) return nb - na;
      return NATURAL_COLLATOR.compare(b, a);
    });
    const activeEpicIds = getActiveEpicIdSet(allNodes, epics);
    const activeEpicNodes = allNodes.filter((n) => activeEpicIds.has(n.epic_id));
    const hasActiveGroupOption = activeEpicIds.size >= 2 && activeEpicNodes.length > 0;
    const presentInfo = pickPresentEpic(allNodes, epics, { requireCards: true, snapshot: s, worktreesData: state.worktreesData });
    const latestEpicId = presentInfo.epicId;
    const highestEpicId = pickLatestActiveEpicId(allNodes, epics, { requireCards: true, snapshot: s, worktreesData: state.worktreesData });
    const isValidScope = (sc) => sc === "all" || (sc === "__active__" && hasActiveGroupOption) || epicIdsInMap.includes(sc);
    let selectedEpic = state.progressMapEpic;
    let autoScoped = false;
    if (state.progressMapAutoFollow) {
      if (selectedEpic === null || !isValidScope(selectedEpic)) {
        selectedEpic = pickDefaultProgressMapEpic(allNodes, epics);
        autoScoped = allNodes.length > 80 && selectedEpic !== "all";
      } else if (selectedEpic === "__active__") {
        autoScoped = allNodes.length > 80;
      } else if (selectedEpic !== "all" || allNodes.length > 80) {
        selectedEpic = pickDefaultProgressMapEpic(allNodes, epics);
        state.progressMapEpic = selectedEpic;
        autoScoped = allNodes.length > 80 && selectedEpic !== "all";
      }
    } else if (selectedEpic === null || !isValidScope(selectedEpic)) {
      selectedEpic = pickDefaultProgressMapEpic(allNodes, epics);
      autoScoped = allNodes.length > 80 && selectedEpic !== "all";
    }

    const filteredNodes = selectedEpic === "all"
      ? allNodes
      : selectedEpic === "__active__"
      ? activeEpicNodes
      : allNodes.filter((n) => n.epic_id === selectedEpic);
    const filteredUidSet = new Set(filteredNodes.map((n) => n.uid));
    const filteredEdges = allEdges.filter((e) => filteredUidSet.has(e.from) && filteredUidSet.has(e.to));

    const mode = state.progressMapMode || "subway";
    const colorMode = state.progressMapColor || "status";
    const svgHtml = mode === "grid"
      ? buildCompletionGridSvgString(filteredNodes, epics, { colorMode, snapshot: s, worktreesData: state.worktreesData })
      : mode === "gantt"
      ? buildGanttTimelineSvgString(filteredNodes, filteredEdges, { colorMode, epics, snapshot: s, worktreesData: state.worktreesData })
      : buildSubwayMapSvgString(filteredNodes, filteredEdges, { colorMode, epics, snapshot: s, worktreesData: state.worktreesData });

    const doneCount = filteredNodes.filter((n) => progressMapStatusBucket(n) === "done").length;
    const epicOptionsHtml = [
      `<option value="all" ${selectedEpic === "all" ? "selected" : ""}>${esc(t("progress_map.all_epics_option", { count: allNodes.length }))}</option>`,
      ...(hasActiveGroupOption
        ? [`<option value="__active__" ${selectedEpic === "__active__" ? "selected" : ""}>${esc(t("progress_map.active_epics_option", { count: activeEpicNodes.length }))}</option>`]
        : []),
      ...epicIdsInMap.map((epId) => {
        const epNodes = allNodes.filter((n) => n.epic_id === epId);
        const epDone = epNodes.filter((n) => progressMapStatusBucket(n) === "done").length;
        return `<option value="${esc(epId)}" ${selectedEpic === epId ? "selected" : ""}>${esc(epId)} (${epDone}/${epNodes.length})</option>`;
      }),
    ].join("");

    const pmTooltip = formatPresentEpicTooltip(presentInfo, epics);
    const showPmHighest = Boolean(highestEpicId && highestEpicId !== "all" && highestEpicId !== latestEpicId);
    const pmRecentLbl = t("progress_map.recent_epic");
    const pmQuickBtnHtml = latestEpicId && latestEpicId !== "all"
      ? (presentInfo.mode === "active"
          ? `<button type="button" class="btn btn-sm is-active-epic" id="pmQuickLatest" aria-pressed="${selectedEpic === latestEpicId}" title="${esc(pmTooltip)}"><span class="pulse-dot active-epic-dot" aria-hidden="true"></span> ${esc(t("progress_map.active_epic"))}</button>`
          : pmRecentLbl === "Recent Epic"
            ? `<button type="button" class="btn btn-sm" id="pmQuickLatest" aria-pressed="${selectedEpic === latestEpicId}" title="${esc(pmTooltip)}">Recent Epic</button>`
            : `<button type="button" class="btn btn-sm" id="pmQuickLatest" aria-pressed="${selectedEpic === latestEpicId}" title="${esc(pmTooltip)}">${esc(pmRecentLbl)}</button>`)
      : "";

    const jumpNowTitle = mode === "gantt"
      ? t("progress_map.jump_now_gantt_title")
      : t("progress_map.jump_now_lane_title");
    const pmJumpNowBtnHtml = `<button type="button" class="btn btn-sm" id="pmJumpNowBtn" data-pm-jump-now="true" title="${esc(jumpNowTitle)}">${esc(t("progress_map.jump_to_now"))}</button>`;

    host.innerHTML = `
      <div class="panel pm-hero-panel" data-collapse-key="overview:progress_map">
        <div class="pane-header-bar pm-header-bar">
          <div class="pm-title-group">
            <h2 class="section-heading">
              <span>${esc(t("overview.progress_map"))}</span>
              <span class="pill pill-mono">${esc(t("progress_map.done_count", { done: doneCount, total: filteredNodes.length }))}</span>
              ${autoScoped ? `<span class="pill pill-claimed pm-scope-badge" title="${esc(t("progress_map.auto_scoped_title", { count: allNodes.length }))}">${esc(t("progress_map.auto_scoped_badge"))}</span>` : ""}
            </h2>
          </div>
          <div class="pm-controls">
            ${pmQuickBtnHtml}
            ${showPmHighest ? `<button type="button" class="btn btn-sm btn-quiet" id="pmQuickHighest" aria-pressed="${selectedEpic === highestEpicId}" title="${esc(t("progress_map.latest_title", { epic: highestEpicId }))}">${esc(t("progress_map.latest"))}</button>` : ""}
            ${pmJumpNowBtnHtml}
            <select id="pmEpicSel" class="pm-epic-select" aria-label="${esc(t("progress_map.epic_scope_aria"))}">
              ${epicOptionsHtml}
            </select>
            <div class="segmented" role="group" aria-label="${esc(t("progress_map.mode_group_aria"))}">
              <button type="button" data-pm-mode="subway" aria-pressed="${mode === "subway"}">${esc(t("progress_map.subway"))}</button>
              <button type="button" data-pm-mode="grid" aria-pressed="${mode === "grid"}">${esc(t("progress_map.grid"))}</button>
              <button type="button" data-pm-mode="gantt" aria-pressed="${mode === "gantt"}">${esc(t("progress_map.gantt"))}</button>
            </div>
            <div class="segmented" role="group" aria-label="${esc(t("progress_map.color_group_aria"))}">
              <button type="button" data-pm-color="status" aria-pressed="${colorMode === "status"}">${esc(t("progress_map.color_status"))}</button>
              <button type="button" data-pm-color="actor" aria-pressed="${colorMode === "actor"}">${esc(t("progress_map.color_agent"))}</button>
            </div>
            <div class="pm-export-group">
              <button type="button" class="btn btn-sm" id="pmExportPngBtn" title="${esc(t("progress_map.export_png_title"))}">${esc(t("progress_map.export_png"))}</button>
              <button type="button" class="btn btn-sm" id="pmExportSvgBtn" title="${esc(t("progress_map.export_svg_title"))}">${esc(t("progress_map.export_svg"))}</button>
              <button type="button" class="btn btn-sm" id="pmExportReplayBtn" title="${esc(t("replay.open_modal_title"))}">${esc(t("replay.open_modal_btn"))}</button>
              <button type="button" class="btn btn-sm btn-primary" id="pmEmbedBtn" title="${esc(t("progress_map.embed_title"))}">${esc(t("progress_map.embed"))}</button>
            </div>
          </div>
        </div>
        <div class="pm-body">
          <div class="pm-canvas-wrap" id="pmCanvasWrap">${svgHtml}</div>
          <div class="pm-legend" aria-label="${esc(t("progress_map.legend_aria"))}">
            ${renderProgressMapLegendHtml(filteredNodes, colorMode)}
            <span class="pm-legend-hint">${esc(t("progress_map.legend_hint"))}</span>
          </div>
        </div>
      </div>
    `;

    const nodeByUid = new Map(filteredNodes.map((n) => [n.uid, n]));
    const epicSel = host.querySelector("#pmEpicSel");
    if (epicSel) {
      epicSel.addEventListener("change", (ev) => {
        state.progressMapAutoFollow = false;
        state.progressMapEpic = ev.target.value;
        renderProgressMap(host, s, h);
      });
    }
    const pmLatestBtn = host.querySelector("#pmQuickLatest");
    if (pmLatestBtn && latestEpicId && latestEpicId !== "all") {
      pmLatestBtn.addEventListener("click", () => {
        state.progressMapAutoFollow = true;
        state.progressMapEpic = latestEpicId;
        renderProgressMap(host, s, h);
      });
    }
    const pmHighestBtn = host.querySelector("#pmQuickHighest");
    if (pmHighestBtn && showPmHighest) {
      pmHighestBtn.addEventListener("click", () => {
        state.progressMapAutoFollow = false;
        state.progressMapEpic = highestEpicId;
        renderProgressMap(host, s, h);
      });
    }
    const pmJumpNowBtn = host.querySelector("#pmJumpNowBtn");
    if (pmJumpNowBtn) {
      pmJumpNowBtn.addEventListener("click", () => {
        const target = pickJumpToNowTarget(allNodes, epics, { snapshot: s, worktreesData: state.worktreesData });
        if (target && target.epic_id && target.epic_id !== "all") {
          const targetInView = target.card
            ? filteredNodes.some((n) => n.uid === target.card.uid)
            : filteredNodes.some((n) => n.epic_id === target.epic_id);
          if (!targetInView) {
            state.progressMapAutoFollow = false;
            state.progressMapEpic = target.epic_id;
            renderProgressMap(host, s, h);
          }
        }
        const canvas = host.querySelector("#pmCanvasWrap");
        const svgEl = host.querySelector("#pmSvg");
        if (!canvas || !svgEl) return;
        const reducedMotion =
          _HAS_WINDOW &&
          typeof window.matchMedia === "function" &&
          window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        const behavior = reducedMotion ? "auto" : "smooth";
        const flashTarget = (el) => {
          if (!el || !el.classList) return;
          el.classList.remove("pm-focus-flash");
          if (!reducedMotion && typeof requestAnimationFrame === "function") {
            requestAnimationFrame(() => el.classList.add("pm-focus-flash"));
          } else {
            el.classList.add("pm-focus-flash");
          }
          setTimeout(() => {
            if (el && el.classList) el.classList.remove("pm-focus-flash");
          }, 1150);
        };
        const cssEscapeAttr = (val) =>
          typeof CSS !== "undefined" && CSS && typeof CSS.escape === "function"
            ? CSS.escape(val)
            : String(val).replace(/["\\]/g, "\\$&");
        const targetUid = target && target.card ? target.card.uid : "";
        const safeUidAttr = targetUid ? cssEscapeAttr(targetUid) : "";
        const targetNodeEl = safeUidAttr ? svgEl.querySelector(`[data-pm-uid="${safeUidAttr}"]`) : null;
        const targetEpicId = target && target.epic_id ? String(target.epic_id) : "";
        const safeEpicAttr = targetEpicId ? cssEscapeAttr(targetEpicId) : "";
        const targetLane = safeEpicAttr ? svgEl.querySelector(`[data-pm-epic="${safeEpicAttr}"]`) : null;
        const presentLane = targetLane || svgEl.querySelector('[data-pm-present="true"]');
        if (mode === "gantt") {
          const nowLine = svgEl.querySelector('[data-gantt-now="true"], .pm-gantt-now-line');
          const nowBadge = svgEl.querySelector('[data-gantt-now-badge="true"]');
          const scrollAnchor = targetNodeEl || nowLine;
          if (scrollAnchor && typeof canvas.getBoundingClientRect === "function" && typeof scrollAnchor.getBoundingClientRect === "function") {
            const wrapRect = canvas.getBoundingClientRect();
            const lineRect = scrollAnchor.getBoundingClientRect();
            const targetLeft = Math.max(0, (canvas.scrollLeft || 0) + (lineRect.left - wrapRect.left) - (canvas.clientWidth || wrapRect.width || 0) / 2);
            if (typeof canvas.scrollTo === "function") {
              canvas.scrollTo({ left: targetLeft, top: 0, behavior });
            } else {
              canvas.scrollLeft = targetLeft;
              canvas.scrollTop = 0;
            }
          } else if (typeof canvas.scrollTo === "function") {
            canvas.scrollTo({ left: 0, top: 0, behavior });
          } else {
            canvas.scrollLeft = 0;
            canvas.scrollTop = 0;
          }
          const scrollTarget = targetNodeEl || nowBadge || nowLine || presentLane || canvas;
          if (scrollTarget && typeof scrollTarget.scrollIntoView === "function") {
            scrollTarget.scrollIntoView({ behavior, block: "nearest", inline: "center" });
          }
          flashTarget(targetNodeEl || presentLane);
          flashTarget(nowLine);
        } else {
          if (typeof canvas.scrollTo === "function") {
            canvas.scrollTo({ left: 0, top: 0, behavior });
          } else {
            canvas.scrollLeft = 0;
            canvas.scrollTop = 0;
          }
          const scrollTarget = targetNodeEl || presentLane || canvas;
          if (scrollTarget && typeof scrollTarget.scrollIntoView === "function") {
            scrollTarget.scrollIntoView({ behavior, block: "nearest", inline: "nearest" });
          }
          flashTarget(targetNodeEl || presentLane);
        }
      });
    }
    host.querySelectorAll("[data-pm-mode]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.progressMapMode = btn.dataset.pmMode;
        renderProgressMap(host, s, h);
      });
    });
    host.querySelectorAll("[data-pm-color]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.progressMapColor = btn.dataset.pmColor;
        renderProgressMap(host, s, h);
      });
    });

    const exportSvgBtn = host.querySelector("#pmExportSvgBtn");
    if (exportSvgBtn) {
      exportSvgBtn.addEventListener("click", () => {
        const svgEl = host.querySelector("#pmSvg");
        if (!svgEl) return;
        const resolved = resolveSvgCssVars(svgEl, {});
        const svgStr = new XMLSerializer().serializeToString(resolved);
        const repoId = (s.meta && s.meta.repo_id) || "repo";
        const fname = `eos-${repoId}-progress-${mode}.svg`;
        downloadTextFile(svgStr, fname, "image/svg+xml;charset=utf-8");
        showToast(t("toast.downloaded_file", { file: fname }), "ok");
      });
    }

    const exportPngBtn = host.querySelector("#pmExportPngBtn");
    if (exportPngBtn) {
      exportPngBtn.addEventListener("click", async () => {
        const svgEl = host.querySelector("#pmSvg");
        if (!svgEl) return;
        const repoId = (s.meta && s.meta.repo_id) || "repo";
        const fname = `eos-${repoId}-progress-${mode}.png`;
        try {
          const blob = await captureSvgElementToPngBlob(svgEl, {});
          downloadBlob(blob, fname);
          showToast(t("toast.downloaded_file", { file: fname }), "ok");
        } catch (_err) {
          showToast(t("progress_map.png_export_failed"), "warn");
        }
      });
    }

    const replayBtn = host.querySelector("#pmExportReplayBtn");
    if (replayBtn) {
      replayBtn.addEventListener("click", () => {
        openReplayModal({ epic: selectedEpic });
      });
    }

    const embedBtn = host.querySelector("#pmEmbedBtn");
    if (embedBtn) {
      embedBtn.addEventListener("click", () => {
        openEmbedCodeDialog({ mode, color: colorMode });
      });
    }

    // Delegated hover tooltip + click-to-inspect
    const canvasWrap = host.querySelector("#pmCanvasWrap");
    if (canvasWrap) {
      const tip = ensurePmFloatingTooltip();
      const hideTip = () => {
        if (tip) tip.hidden = true;
      };
      const showNodeTip = (nodeEl, clientX, clientY) => {
        if (!tip || !nodeEl) return;
        const uid = nodeEl.getAttribute("data-pm-uid");
        const n = nodeByUid.get(uid);
        if (!n) return;
        const depsTxt = (n.depends_on || []).length ? n.depends_on.join(", ") : t("common.none");
        const telTxt = formatTelemetrySummary(n.telemetry);
        tip.innerHTML = `
          <div class="pm-tip-head">
            <span class="pill pill-mono">${esc(n.id)}</span>
            <span class="pill ${pillClass(n.effective_status)}">${esc(statusLabel(n.effective_status))}</span>
          </div>
          <div class="pm-tip-title">${esc(n.title)}</div>
          <div class="pm-tip-meta">
            <div><strong>${esc(t("common.epic"))}:</strong> ${esc(n.epic_id)}</div>
            <div><strong>${esc(t("common.actor"))}:</strong> ${esc(n.actor || t("common.unassigned"))}</div>
            <div><strong>${esc(t("inspector.depends_on"))}:</strong> ${esc(depsTxt)}</div>
            ${telTxt ? `<div><strong>${esc(t("inspector.telemetry"))}:</strong> ${esc(telTxt)}</div>` : ""}
          </div>
        `;
        tip.hidden = false;
        positionPmTooltip(tip, clientX, clientY);
      };

      canvasWrap.addEventListener("mouseover", (ev) => {
        const nodeEl = ev.target && ev.target.closest ? ev.target.closest("[data-pm-uid]") : null;
        if (nodeEl) showNodeTip(nodeEl, ev.clientX, ev.clientY);
      });
      canvasWrap.addEventListener("mousemove", (ev) => {
        if (tip && !tip.hidden) positionPmTooltip(tip, ev.clientX, ev.clientY);
      });
      canvasWrap.addEventListener("mouseout", (ev) => {
        const fromNode = ev.target && ev.target.closest ? ev.target.closest("[data-pm-uid]") : null;
        const toNode = ev.relatedTarget && ev.relatedTarget.closest ? ev.relatedTarget.closest("[data-pm-uid]") : null;
        if (fromNode && fromNode !== toNode) hideTip();
      });
      canvasWrap.addEventListener("mouseleave", hideTip);
      canvasWrap.addEventListener("click", (ev) => {
        const nodeEl = ev.target && ev.target.closest ? ev.target.closest("[data-pm-uid]") : null;
        if (!nodeEl) return;
        hideTip();
        const uid = nodeEl.getAttribute("data-pm-uid");
        if (uid) inspectFn(uid);
      });
      canvasWrap.addEventListener("keydown", (ev) => {
        if (ev.key !== "Enter" && ev.key !== " ") return;
        const nodeEl = ev.target && ev.target.closest ? ev.target.closest("[data-pm-uid]") : null;
        if (!nodeEl) return;
        ev.preventDefault();
        hideTip();
        const uid = nodeEl.getAttribute("data-pm-uid");
        if (uid) inspectFn(uid);
      });
    }

    if (typeof applyCollapsiblePanes === "function") {
      applyCollapsiblePanes(host);
    }
    return true;
  }

  // --- Generic Declarative Optional Module Renderer ---

  function renderModKpiCards(entries) {
    if (!entries || !entries.length) return "";
    return `<div class="kpi-grid mod-kpi-grid">${entries
      .map(
        (k) => `<div class="kpi-card" style="cursor:default">
          <div class="kpi-label">${esc(k.label)}</div>
          <div class="kpi-value" style="${k.color ? "color:" + k.color : ""}">${esc(k.val)}</div>
          ${k.sub ? `<div class="kpi-sub">${esc(k.sub)}</div>` : ""}
        </div>`
      )
      .join("")}</div>`;
  }

  function renderModCardLinkBtn(epic, cardId) {
    if (!cardId) return "";
    const uid = findItemUidByCardRef(epic || "", cardId) || (epic ? `${epic}/${cardId}` : cardId);
    const label = epic ? `${epic}/${cardId}` : cardId;
    return `<button type="button" class="btn btn-sm" data-open-item="${esc(uid)}"><code>${esc(label)}</code></button>`;
  }

  function sortModTableRows(rows, sortKey) {
    const sortState = state.moduleTableSorts && state.moduleTableSorts[sortKey];
    if (!sortState || !sortState.col) return rows;
    const col = sortState.col;
    const mul = sortState.dir === "desc" ? -1 : 1;
    return rows.slice().sort((a, b) => {
      const va = a && a[col] != null ? a[col] : "";
      const vb = b && b[col] != null ? b[col] : "";
      if (typeof va === "number" && typeof vb === "number") return (va - vb) * mul;
      return NATURAL_COLLATOR.compare(String(va), String(vb)) * mul;
    });
  }

  function renderLeanModuleBody(modData) {
    const sum = modData.summary || {};
    const totalDecls = Number(sum.total_decls || 0);
    const provedDecls = Number(sum.proved_decls || 0);
    const sorryCount = Number(sum.sorry_count || 0);
    const pct = sum.completion_pct != null ? Number(sum.completion_pct) : (totalDecls ? (provedDecls / totalDecls) * 100 : 100);
    const soundErrs = Number(sum.soundness_errors || 0);
    const vacWarns = Number(sum.vacuity_warnings || 0);
    const unusedWarns = Number(sum.unused_premise_warnings || 0);

    const kpisHtml = renderModKpiCards([
      { label: t("modules.lean.declarations"), val: totalDecls, sub: t("modules.lean.files_locked_sub", { files: sum.total_files || 0, locked: sum.locked_files || 0 }) },
      { label: t("modules.lean.proved"), val: provedDecls, sub: t("modules.lean.pct_proved", { pct: pct.toFixed(1) }), color: "var(--ok)" },
      { label: t("modules.lean.remaining_sorrys"), val: sorryCount, sub: t("modules.lean.across_files", { count: sum.sorry_files || 0 }), color: sorryCount === 0 ? "var(--ok)" : "var(--danger)" },
      { label: t("modules.lean.load_bearing"), val: sum.load_bearing_decls || 0, sub: t("modules.lean.dead_branch_sub", { count: sum.dead_branch_decls || 0 }), color: "var(--accent)" },
      { label: t("modules.lean.axiom_vacuity"), val: soundErrs + vacWarns, sub: t("modules.lean.audit_sub", { sound: soundErrs, vac: vacWarns, unused: unusedWarns }), color: soundErrs ? "var(--danger)" : vacWarns ? "var(--warn)" : "var(--ok)" },
      { label: t("modules.lean.cycles"), val: sum.cycle_count || 0, sub: t("modules.lean.cards_done_sub", { done: sum.done_cards || 0, total: sum.total_cards || 0 }), color: (sum.cycle_count || 0) > 0 ? "var(--danger)" : "var(--ok)" },
    ]);

    const goals = Array.isArray(modData.goal_theorems) ? modData.goal_theorems : [];
    const progressPanel = `
      <div class="panel" style="margin-bottom:14px" data-collapse-key="module:lean:progress">
        <h3 class="section-heading"><span>${esc(t("modules.lean.sorry_burndown_title"))}</span><span class="pill ${sorryCount === 0 ? "pill-done" : "pill-held"}">${esc(t("modules.lean.pct_proved", { pct: pct.toFixed(1) }))}</span></h3>
        <div class="mod-progress-track"><div class="mod-progress-fill" style="width:${Math.max(0, Math.min(100, pct)).toFixed(1)}%"></div></div>
        ${
          goals.length
            ? `<div style="display:flex;flex-wrap:wrap;gap:6px;margin-top:10px;align-items:center">
                <span style="font-size:12px;color:var(--text-secondary);font-weight:600">${esc(t("modules.lean.goal_theorems"))}:</span>
                ${goals.map((g) => `<span class="pill pill-mono">${esc(g)}</span>`).join("")}
              </div>`
            : ""
        }
      </div>
    `;

    const burndown = Array.isArray(modData.sorry_burndown) ? modData.sorry_burndown : [];
    const burndownHtml = `
      <div class="panel" style="margin-bottom:14px" data-collapse-key="module:lean:burndown">
        <h3 class="section-heading"><span>${esc(t("modules.lean.burndown_title"))}</span><span class="pill">${esc(t("modules.files_count", { count: burndown.length }))}</span></h3>
        ${
          burndown.length
            ? `<div class="board-table-wrap"><table class="data-table">
                <thead><tr><th>${esc(t("modules.col_file"))}</th><th>${esc(t("modules.col_module"))}</th><th>${esc(t("modules.lean.col_proved_total"))}</th><th>${esc(t("modules.lean.remaining_sorrys"))}</th><th>${esc(t("modules.col_flags"))}</th></tr></thead>
                <tbody>
                  ${burndown.map((r) => {
                    const tot = Number(r.total_decls || 0);
                    const prv = Number(r.proved_decls || 0);
                    const sc = Number(r.sorry_count || 0);
                    const fp = tot ? Math.round((prv / tot) * 100) : 100;
                    return `<tr>
                      <td><code>${esc(r.file || "")}</code></td>
                      <td><code>${esc(r.module || "")}</code></td>
                      <td>${prv}/${tot} (${fp}%)</td>
                      <td><span class="pill ${sc === 0 ? "pill-done" : "pill-danger"}">${sc}</span></td>
                      <td>${r.locked ? `<span class="pill pill-claimed">${esc(t("modules.lean.flag_locked"))}</span> ` : ""}${r.load_bearing ? `<span class="pill pill-ready">${esc(t("modules.lean.load_bearing"))}</span>` : `<span class="pill">${esc(t("modules.lean.flag_support"))}</span>`}</td>
                    </tr>`;
                  }).join("")}
                </tbody>
              </table></div>`
            : `<div class="empty-state">${esc(t("modules.lean.empty_files"))}</div>`
        }
      </div>
    `;

    const lbg = modData.load_bearing_graph || {};
    const lbgNodes = Array.isArray(lbg.nodes) ? lbg.nodes : [];
    const lbgEdges = Array.isArray(lbg.edges) ? lbg.edges : [];
    const leanCards = Array.isArray(modData.cards) ? modData.cards : [];
    const dagPanel = `
      <div class="panel" style="margin-bottom:14px" data-collapse-key="module:lean:dag">
        <h3 class="section-heading"><span>${esc(t("modules.lean.dag_title"))}</span><span class="pill pill-mono">${esc(t("modules.lean.decls_edges", { decls: lbgNodes.length, edges: lbgEdges.length }))}</span></h3>
        ${
          leanCards.length
            ? `<div class="board-table-wrap"><table class="data-table">
                <thead><tr><th>${esc(t("modules.col_card"))}</th><th>${esc(t("common.title"))}</th><th>${esc(t("common.status"))}</th><th>${esc(t("modules.lean.col_axioms_checked"))}</th><th>${esc(t("modules.lean.col_role"))}</th></tr></thead>
                <tbody>
                  ${leanCards.map((c) => `<tr>
                    <td>${renderModCardLinkBtn(c.epic, c.id)}</td>
                    <td>${esc(c.title || "")}</td>
                    <td><span class="pill ${pillClass(c.status)}">${esc(statusLabel(c.status || "todo"))}</span></td>
                    <td>${c.axioms_checked ? `<span class="pill pill-done">${esc(t("modules.lean.axioms_verified"))}</span>` : `<span class="pill pill-held">${esc(t("status.pending"))}</span>`}</td>
                    <td>${c.dead_branch ? `<span class="pill pill-moved">${esc(t("modules.lean.role_dead_branch"))}</span>` : `<span class="pill pill-ready">${esc(t("modules.lean.load_bearing"))}</span>`}</td>
                  </tr>`).join("")}
                </tbody>
              </table></div>`
            : `<div style="font-size:12.5px;color:var(--text-secondary)">${esc(t("modules.lean.decl_summary", { goals: lbgNodes.filter((n) => n.is_goal).length, load_bearing: lbgNodes.filter((n) => n.load_bearing).length, sorry_count: lbgNodes.filter((n) => n.has_sorry).length }))}</div>`
        }
      </div>
    `;

    const audit = modData.audit || {};
    const findings = [
      ...(Array.isArray(audit.soundness_findings) ? audit.soundness_findings : []).map((f) => ({ kind: t("modules.lean.finding_soundness"), sev: "pill-danger", text: typeof f === "string" ? f : JSON.stringify(f) })),
      ...(Array.isArray(audit.vacuity_findings) ? audit.vacuity_findings : []).map((f) => ({ kind: t("modules.lean.finding_vacuity"), sev: "pill-held", text: typeof f === "string" ? f : JSON.stringify(f) })),
      ...(Array.isArray(audit.unused_premises) ? audit.unused_premises : []).map((f) => ({ kind: t("modules.lean.finding_unused"), sev: "pill-moved", text: typeof f === "string" ? f : JSON.stringify(f) })),
    ];
    const auditPanel = `
      <div class="panel" data-collapse-key="module:lean:audit">
        <h3 class="section-heading"><span>${esc(t("modules.lean.audit_title"))}</span><span class="pill ${findings.length ? "pill-held" : "pill-done"}">${findings.length || esc(t("common.clean"))}</span></h3>
        ${
          findings.length
            ? `<div class="list-stack">${findings.map((f) => `<div class="list-row" style="cursor:default"><div><span class="pill ${f.sev}">${esc(f.kind)}</span> ${esc(f.text)}</div></div>`).join("")}</div>`
            : `<div class="empty-state">${esc(t("modules.lean.audit_clean"))}</div>`
        }
      </div>
    `;

    return `${kpisHtml}${progressPanel}${burndownHtml}${dagPanel}${auditPanel}`;
  }

  function renderExperimentsModuleBody(modData) {
    const sum = modData.summary || {};
    const kpisHtml = renderModKpiCards([
      { label: t("modules.experiments.kpi_experiments"), val: sum.total_cards || 0, sub: t("modules.experiments.waves_sub", { count: sum.wave_count || 0 }) },
      { label: t("modules.experiments.kpi_kept"), val: (sum.kept || 0) + (sum.beam_kept || 0), sub: t("modules.experiments.kept_sub", { kept: sum.kept || 0, beam: sum.beam_kept || 0 }), color: "var(--ok)" },
      { label: t("modules.experiments.kpi_discarded"), val: sum.discarded || 0, sub: t("modules.experiments.discarded_sub"), color: (sum.discarded || 0) ? "var(--danger)" : "" },
      { label: t("status.pending"), val: sum.pending || 0, sub: t("modules.experiments.pending_sub"), color: (sum.pending || 0) ? "var(--warn)" : "" },
      { label: t("modules.experiments.kpi_ledger_runs"), val: sum.ledger_runs || 0, sub: t("modules.experiments.ledger_sub"), color: "var(--accent)" },
    ]);

    const waves = Array.isArray(modData.waves) ? modData.waves : [];
    const wavesHtml = waves.length
      ? `<div class="mod-wave-strip">${waves.map((w) => `<span class="pill pill-mono">${esc(t("modules.experiments.wave_summary", { wave: w.wave, keep: w.keep || 0, beam: w.beam_keep || 0, discard: w.discard || 0, total: w.total || 0 }))}</span>`).join("")}</div>`
      : "";

    const rawBoard = Array.isArray(modData.leaderboard) ? modData.leaderboard : [];
    const board = sortModTableRows(rawBoard, "experiments:leaderboard");
    const keepPill = (kd) => {
      const k = String(kd || "pending").toLowerCase();
      if (k === "keep" || k === "beam_keep") return "pill-done";
      if (k === "discard") return "pill-danger";
      return "pill-held";
    };
    const lbPanel = `
      <div class="panel" style="margin-bottom:14px" data-collapse-key="module:experiments:leaderboard">
        <h3 class="section-heading"><span>${esc(t("modules.experiments.leaderboard_title"))}</span><span class="pill">${esc(t("modules.entries_count", { count: board.length }))}</span></h3>
        ${wavesHtml}
        ${
          board.length
            ? `<div class="board-table-wrap"><table class="data-table">
                <thead><tr>
                  <th class="mod-sortable-th" data-mod-sort="experiments:leaderboard" data-col="id">${esc(t("modules.col_card"))}</th>
                  <th class="mod-sortable-th" data-mod-sort="experiments:leaderboard" data-col="title">${esc(t("common.title"))}</th>
                  <th class="mod-sortable-th" data-mod-sort="experiments:leaderboard" data-col="wave">${esc(t("modules.experiments.col_wave"))}</th>
                  <th class="mod-sortable-th" data-mod-sort="experiments:leaderboard" data-col="metric_name">${esc(t("modules.experiments.col_metric"))}</th>
                  <th class="mod-sortable-th" data-mod-sort="experiments:leaderboard" data-col="baseline_value">${esc(t("modules.experiments.col_baseline"))}</th>
                  <th class="mod-sortable-th" data-mod-sort="experiments:leaderboard" data-col="candidate_value">${esc(t("modules.experiments.col_candidate"))}</th>
                  <th class="mod-sortable-th" data-mod-sort="experiments:leaderboard" data-col="delta">${esc(t("modules.experiments.col_delta"))}</th>
                  <th class="mod-sortable-th" data-mod-sort="experiments:leaderboard" data-col="keep_decision">${esc(t("modules.experiments.col_decision"))}</th>
                </tr></thead>
                <tbody>
                  ${board.map((r) => {
                    const dir = String(r.metric_direction || "min").toLowerCase();
                    const dNum = typeof r.delta === "number" ? r.delta : null;
                    const improved = dNum !== null && ((dir === "min" && dNum < 0) || (dir === "max" && dNum > 0));
                    const regressed = dNum !== null && ((dir === "min" && dNum > 0) || (dir === "max" && dNum < 0));
                    const deltaCls = improved ? "mod-delta-pos" : (regressed ? "mod-delta-neg" : "");
                    return `<tr>
                      <td>${renderModCardLinkBtn(r.epic, r.id)}</td>
                      <td>${esc(r.title || "")}</td>
                      <td>${r.wave != null ? `<span class="pill pill-mono">W${esc(r.wave)}</span>` : "—"}</td>
                      <td><code>${esc(r.metric_name || "—")}</code> <span style="font-size:11px;color:var(--text-muted)">(${esc(dir)})</span></td>
                      <td>${r.baseline_value != null ? esc(r.baseline_value) : "—"}</td>
                      <td><strong>${r.candidate_value != null ? esc(r.candidate_value) : "—"}</strong></td>
                      <td class="${deltaCls}">${dNum !== null ? esc((dNum > 0 ? "+" : "") + dNum) : "—"}</td>
                      <td><span class="pill ${keepPill(r.keep_decision)}">${esc(r.keep_decision || "pending")}</span></td>
                    </tr>`;
                  }).join("")}
                </tbody>
              </table></div>`
            : `<div class="empty-state">${esc(t("modules.experiments.empty"))}</div>`
        }
      </div>
    `;

    const ledger = Array.isArray(modData.recent_ledger) ? modData.recent_ledger : [];
    const ledgerPanel = ledger.length
      ? `<div class="panel" data-collapse-key="module:experiments:ledger">
          <h3 class="section-heading"><span>${esc(t("modules.experiments.recent_ledger"))}</span><span class="pill">${ledger.length}</span></h3>
          ${renderGenericObjectTable(ledger, "experiments:ledger")}
        </div>`
      : "";

    return `${kpisHtml}${lbPanel}${ledgerPanel}`;
  }

  function renderReleasesModuleBody(modData) {
    const sum = modData.summary || {};
    const kpisHtml = renderModKpiCards([
      { label: t("modules.releases.kpi_releases"), val: sum.releases || 0, sub: t("modules.releases.ready_sub", { count: sum.ready_releases || 0 }), color: "var(--accent)" },
      { label: t("modules.releases.kpi_ready"), val: sum.ready_releases || 0, sub: t("modules.releases.gates_passing_sub"), color: "var(--ok)" },
      { label: t("modules.releases.kpi_incidents"), val: sum.incidents || 0, sub: t("modules.releases.open_sev_sub", { count: sum.open_sev0_sev1 || 0 }), color: (sum.open_sev0_sev1 || 0) ? "var(--danger)" : "" },
      { label: t("modules.releases.kpi_blocking_bugs"), val: sum.open_p0_p1_bugs || 0, sub: t("modules.releases.blocking_bugs_sub"), color: (sum.open_p0_p1_bugs || 0) ? "var(--danger)" : "var(--ok)" },
    ]);

    const releases = Array.isArray(modData.releases) ? modData.releases : [];
    const relPanel = `
      <div class="panel" style="margin-bottom:14px" data-collapse-key="module:releases:train">
        <h3 class="section-heading"><span>${esc(t("modules.releases.train_title"))}</span><span class="pill">${esc(t("modules.releases.releases_count", { count: releases.length }))}</span></h3>
        ${
          releases.length
            ? `<div class="board-table-wrap"><table class="data-table">
                <thead><tr><th>${esc(t("modules.col_card"))}</th><th>${esc(t("modules.releases.col_version"))}</th><th>${esc(t("common.title"))}</th><th>${esc(t("common.status"))}</th><th>${esc(t("modules.releases.col_readiness"))}</th></tr></thead>
                <tbody>
                  ${releases.map((r) => {
                    const gates = Array.isArray(r.release_gates) ? r.release_gates : [];
                    const blockers = Array.isArray(r.blockers) ? r.blockers : [];
                    const warnings = Array.isArray(r.warnings) ? r.warnings : [];
                    return `<tr>
                      <td>${renderModCardLinkBtn(r.epic, r.id)}</td>
                      <td><span class="pill pill-mono">${esc(r.release_tag || r.id || t("modules.releases.untagged"))}</span>${r.previous_tag ? `<div style="font-size:11px;color:var(--text-muted)">${esc(t("modules.releases.from_tag", { tag: r.previous_tag }))}</div>` : ""}</td>
                      <td>${esc(r.title || "")}</td>
                      <td><span class="pill ${pillClass(r.status)}">${esc(statusLabel(r.status || "todo"))}</span></td>
                      <td>
                        <span class="pill ${r.ready ? "pill-done" : "pill-danger"}">${r.ready ? esc(t("status.ready")) : esc(t("modules.releases.blocked_count", { count: blockers.length }))}</span>
                        <span class="pill">${esc(t("modules.releases.gates_count", { count: gates.length }))}</span>
                        ${gates.length ? `<div style="margin-top:4px;font-size:11.5px;color:var(--text-secondary)">${gates.map((g) => `<code>${esc(g)}</code>`).join(" · ")}</div>` : ""}
                        ${blockers.length ? `<div style="margin-top:4px;font-size:11.5px;color:var(--danger)">${blockers.map((b) => esc(b)).join("; ")}</div>` : ""}
                        ${warnings.length ? `<div style="margin-top:2px;font-size:11.5px;color:var(--warn)">${warnings.map((w) => esc(w)).join("; ")}</div>` : ""}
                      </td>
                    </tr>`;
                  }).join("")}
                </tbody>
              </table></div>`
            : `<div class="empty-state">${esc(t("modules.releases.empty"))}</div>`
        }
      </div>
    `;

    const incidents = Array.isArray(modData.incidents) ? modData.incidents : [];
    const incPanel = incidents.length
      ? `<div class="panel" style="margin-bottom:14px" data-collapse-key="module:releases:incidents">
          <h3 class="section-heading"><span>${esc(t("modules.releases.kpi_incidents"))}</span><span class="pill">${incidents.length}</span></h3>
          <div class="board-table-wrap"><table class="data-table">
            <thead><tr><th>${esc(t("modules.col_card"))}</th><th>${esc(t("modules.releases.col_severity"))}</th><th>${esc(t("common.title"))}</th><th>${esc(t("common.status"))}</th><th>${esc(t("modules.releases.col_root_cause"))}</th></tr></thead>
            <tbody>${incidents.map((inc) => `<tr>
              <td>${renderModCardLinkBtn(inc.epic, inc.id)}</td>
              <td><span class="pill">${esc(inc.incident_severity || "—")}</span></td>
              <td>${esc(inc.title || "")}</td>
              <td><span class="pill ${pillClass(inc.status)}">${esc(statusLabel(inc.status || ""))}</span></td>
              <td>${inc.root_cause_card ? renderModCardLinkBtn(inc.epic, inc.root_cause_card) : "—"}</td>
            </tr>`).join("")}</tbody>
          </table></div>
        </div>`
      : "";

    const bugs = Array.isArray(modData.open_p0_p1_bugs) ? modData.open_p0_p1_bugs : [];
    const bugsPanel = bugs.length
      ? `<div class="panel" data-collapse-key="module:releases:bugs">
          <h3 class="section-heading"><span>${esc(t("modules.releases.blocking_bugs_title"))}</span><span class="pill pill-bug">${bugs.length}</span></h3>
          <div class="board-table-wrap"><table class="data-table">
            <thead><tr><th>${esc(t("modules.col_card"))}</th><th>${esc(t("modules.releases.col_severity"))}</th><th>${esc(t("common.title"))}</th><th>${esc(t("common.status"))}</th></tr></thead>
            <tbody>${bugs.map((b) => `<tr>
              <td>${renderModCardLinkBtn(b.epic, b.id)}</td>
              <td><span class="pill pill-sev-${esc(b.severity)}">${esc(b.severity || "P0")}</span></td>
              <td>${esc(b.title || "")}</td>
              <td><span class="pill ${pillClass(b.status)}">${esc(statusLabel(b.status || ""))}</span></td>
            </tr>`).join("")}</tbody>
          </table></div>
        </div>`
      : "";

    return `${kpisHtml}${relPanel}${incPanel}${bugsPanel}`;
  }

  function renderOpsModuleBody(modData) {
    const sum = modData.summary || {};
    const piiOk = modData.pii_scan_ok !== false && Number(sum.pii_violations || 0) === 0;
    const kpisHtml = renderModKpiCards([
      { label: t("modules.ops.kpi_open"), val: sum.open_public_crm || 0, sub: t("modules.ops.public_safe_sub") },
      { label: t("modules.ops.kpi_due_7d"), val: sum.due_count || 0, sub: t("modules.ops.due_sub", { overdue: sum.overdue_count || 0, due_soon: sum.due_soon_count || 0 }), color: (sum.overdue_count || 0) ? "var(--danger)" : "var(--warn)" },
      { label: t("modules.ops.kpi_overdue"), val: sum.overdue_count || 0, sub: t("modules.ops.overdue_sub"), color: (sum.overdue_count || 0) ? "var(--danger)" : "var(--ok)" },
      { label: t("modules.ops.kpi_pii"), val: piiOk ? t("common.clean") : (sum.pii_violations || 1), sub: sum.public_export_excluded ? t("modules.ops.pii_excluded_sub") : t("modules.ops.pii_masked_sub"), color: piiOk ? "var(--ok)" : "var(--danger)" },
    ]);

    const dueItems = Array.isArray(modData.due_items) ? modData.due_items : [];
    const duePanel = `
      <div class="panel" data-collapse-key="module:ops:due">
        <h3 class="section-heading"><span>${esc(t("modules.ops.due_title"))}</span><span class="pill">${esc(t("modules.items_count_parens", { count: dueItems.length }))}</span></h3>
        ${
          dueItems.length
            ? `<div class="board-table-wrap"><table class="data-table">
                <thead><tr><th>${esc(t("modules.col_card"))}</th><th>${esc(t("common.title"))}</th><th>${esc(t("modules.ops.col_org"))}</th><th>${esc(t("modules.ops.col_stage"))}</th><th>${esc(t("modules.ops.col_next_due"))}</th><th>${esc(t("modules.ops.col_urgency"))}</th></tr></thead>
                <tbody>
                  ${dueItems.map((it) => `<tr>
                    <td>${renderModCardLinkBtn(it.epic, it.id)}</td>
                    <td>${esc(it.title || "")}</td>
                    <td>${esc(it.org || it.account || "—")}</td>
                    <td>${it.pipeline_stage ? `<span class="pill">${esc(it.pipeline_stage)}</span>` : "—"}</td>
                    <td><code>${esc(it.next_due || "—")}</code></td>
                    <td><span class="pill ${it.overdue ? "pill-danger" : "pill-deferred"}">${it.overdue ? esc(t("modules.ops.kpi_overdue")) : (it.days_until_due != null ? esc(t("modules.ops.in_days", { days: it.days_until_due })) : esc(t("modules.ops.due_soon")))}</span></td>
                  </tr>`).join("")}
                </tbody>
              </table></div>`
            : `<div class="empty-state">${esc(t("modules.ops.empty"))}</div>`
        }
      </div>
    `;
    return `${kpisHtml}${duePanel}`;
  }

  function renderGithubBridgeModuleBody(modData, snap) {
    const data = modData || {};
    const sum = data.summary || {};
    const pr = getProofReadinessData({
      ...(snap || SNAP || {}),
      modules: { ...((snap && snap.modules) || {}), github_bridge: data },
    });
    const prCfg = pr.config || {};
    const missingTotal = Number(pr.missing_receipts || 0) + Number(pr.stale_or_invalid_receipts || 0);

    const kpisHtml = renderModKpiCards([
      {
        label: t("proof.kpi_ready"),
        val: `${pr.ready_cards} / ${pr.total_cards}`,
        sub: t("proof.kpi_ready_sub", { ready: pr.ready_cards, total: pr.total_cards }),
        color: pr.blocked_cards === 0 && pr.total_cards > 0 ? "var(--ok)" : "var(--accent)",
      },
      {
        label: t("proof.kpi_missing_receipts"),
        val: missingTotal,
        sub: t("proof.kpi_missing_sub", { missing: pr.missing_receipts, stale: pr.stale_or_invalid_receipts }),
        color: missingTotal > 0 ? "var(--danger)" : "var(--ok)",
      },
      {
        label: t("proof.kpi_cross_model"),
        val: pr.cross_model_cards,
        sub: t("proof.kpi_cross_model_sub", { self_audit: pr.self_audit_cards }),
        color: pr.cross_model_cards > 0 ? "var(--ok)" : "var(--warn)",
      },
      {
        label: t("proof.kpi_linked_issues"),
        val: sum.linked_cards || 0,
        sub: t("proof.kpi_linked_sub", { open: sum.open_linked_cards || 0, done: sum.done_linked_cards || 0 }),
      },
    ]);

    const policyHtml = `
      <div class="proof-policy-pills">
        <span class="pill ${prCfg.strict_scope ? "pill-ready" : "pill-todo"}">${esc(t("proof.policy_strict_scope"))}: ${esc(prCfg.strict_scope ? t("proof.val_required") : t("proof.val_pending"))}</span>
        <span class="pill ${prCfg.require_cross_model ? "pill-ready" : "pill-todo"}">${esc(t("proof.policy_cross_model"))}: ${esc(prCfg.require_cross_model ? t("proof.val_required") : t("proof.val_pending"))}</span>
        <span class="pill ${prCfg.require_head_match !== false ? "pill-ready" : "pill-todo"}">${esc(t("proof.policy_head_match"))}: ${esc(prCfg.require_head_match !== false ? t("proof.val_required") : t("proof.val_pending"))}</span>
      </div>
    `;

    const setupPanel = `
      <details class="dirty-diff-panel proof-readiness-panel" open>
        <summary class="dirty-diff-summary">
          <span class="dirty-diff-summary-left">
            <span class="dirty-diff-summary-caret" aria-hidden="true">▸</span>
            <span>🛡 ${esc(t("proof.setup_heading"))}</span>
          </span>
          <span class="pill pill-mono">${esc(t("proof.kpi_ready_sub", { ready: pr.ready_cards, total: pr.total_cards }))}</span>
        </summary>
        <div class="dirty-diff-body proof-readiness-body">
          ${policyHtml}
          ${renderProofSetupSnippetsHtml()}
        </div>
      </details>
    `;

    const prCards = Array.isArray(pr.cards) ? pr.cards : [];
    const cardsPanel = `
      <div class="panel" style="margin-bottom:14px" data-collapse-key="module:github_bridge:proof_cards">
        <h3 class="section-heading"><span>${esc(t("proof.table_title", { count: prCards.length }))}</span><span class="pill pill-mono">${esc(t("proof.kpi_ready_sub", { ready: pr.ready_cards, total: pr.total_cards }))}</span></h3>
        ${
          prCards.length
            ? `<div class="board-table-wrap"><table class="data-table">
                <thead><tr><th>${esc(t("proof.col_epic"))}</th><th>${esc(t("proof.col_card"))}</th><th>${esc(t("proof.col_title"))}</th><th>${esc(t("proof.col_status"))}</th><th>${esc(t("proof.col_checks"))}</th></tr></thead>
                <tbody>
                  ${prCards.map((c) => {
                    const cls = classifyCardProofReadiness(c, prCfg);
                    return `<tr>
                      <td><code>${esc(c.epic || "")}</code></td>
                      <td>${renderModCardLinkBtn(c.epic, c.id)}</td>
                      <td>${esc(c.title || "")}</td>
                      <td>
                        <span class="pill ${esc(cls.pillClass)}">${esc(cls.label)}</span>
                        ${cls.sameModelNotice ? `<span class="pill pill-deferred">${esc(t("proof.same_model_notice"))}</span>` : ""}
                      </td>
                      <td>
                        <span class="pill ${c.has_valid_receipt ? "pill-ready" : "pill-danger"}">${esc(t("proof.check_receipt"))}</span>
                        <span class="pill ${c.has_owns_paths ? "pill-ready" : "pill-warn"}">${esc(t("proof.check_owns_paths"))}</span>
                      </td>
                    </tr>`;
                  }).join("")}
                </tbody>
              </table></div>`
            : `<div class="empty-state">${esc(t("proof.empty_cards"))}</div>`
        }
      </div>
    `;

    const linkedCards = Array.isArray(data.linked_cards) ? data.linked_cards : [];
    const linkedPanel = `
      <div class="panel" data-collapse-key="module:github_bridge:linked_cards">
        <h3 class="section-heading"><span>${esc(t("proof.linked_cards_title"))}</span><span class="pill">${esc(t("modules.items_count_parens", { count: linkedCards.length }))}</span></h3>
        ${
          linkedCards.length
            ? `<div class="board-table-wrap"><table class="data-table">
                <thead><tr><th>${esc(t("proof.col_epic"))}</th><th>${esc(t("proof.col_card"))}</th><th>${esc(t("proof.col_title"))}</th><th>${esc(t("common.status"))}</th></tr></thead>
                <tbody>
                  ${linkedCards.map((lc) => `<tr>
                    <td><code>${esc(lc.epic || "")}</code></td>
                    <td>${renderModCardLinkBtn(lc.epic, lc.id)}</td>
                    <td>${esc(lc.title || "")}</td>
                    <td><span class="pill ${pillClass(lc.status)}">${esc(statusLabel(lc.status || "todo"))}</span></td>
                  </tr>`).join("")}
                </tbody>
              </table></div>`
            : `<div class="empty-state">${esc(t("proof.empty_linked"))}</div>`
        }
      </div>
    `;

    return `${kpisHtml}${setupPanel}${cardsPanel}${linkedPanel}`;
  }

  function renderGenericObjectTable(rows, sortKey) {
    if (!Array.isArray(rows) || !rows.length) return `<div class="empty-state">${esc(t("modules.no_entries"))}</div>`;
    const colSet = new Set();
    rows.slice(0, 50).forEach((r) => {
      if (r && typeof r === "object" && !Array.isArray(r)) {
        Object.keys(r).forEach((k) => colSet.add(k));
      }
    });
    const cols = Array.from(colSet).slice(0, 10);
    if (!cols.length) {
      return `<div style="display:flex;flex-wrap:wrap;gap:6px">${rows.map((v) => `<span class="pill">${esc(String(v))}</span>`).join("")}</div>`;
    }
    const sorted = sortModTableRows(rows, sortKey);
    const sortState = (state.moduleTableSorts && state.moduleTableSorts[sortKey]) || {};
    return `<div class="board-table-wrap"><table class="data-table">
      <thead><tr>${cols.map((c) => {
        const indicator = sortState.col === c ? (sortState.dir === "desc" ? " ↓" : " ↑") : "";
        return `<th class="mod-sortable-th" data-mod-sort="${esc(sortKey)}" data-col="${esc(c)}">${esc(c.replace(/_/g, " "))}${indicator}</th>`;
      }).join("")}</tr></thead>
      <tbody>${sorted.map((r) => `<tr>${cols.map((c) => {
        const val = r && r[c];
        if (val == null || val === "") return "<td>—</td>";
        if (typeof val === "object") return `<td><code>${esc(JSON.stringify(val))}</code></td>`;
        if (c === "id" && r.epic) return `<td>${renderModCardLinkBtn(r.epic, String(val))}</td>`;
        return `<td>${esc(String(val))}</td>`;
      }).join("")}</tr>`).join("")}</tbody>
    </table></div>`;
  }

  function renderGenericModuleBody(modName, modData) {
    if (!modData || typeof modData !== "object") {
      return `<div class="panel"><div class="empty-state">${esc(t("modules.generic.no_payload", { module: modName }))}</div></div>`;
    }
    const parts = [];
    if (modData.summary && typeof modData.summary === "object" && !Array.isArray(modData.summary)) {
      const kpis = Object.entries(modData.summary).map(([k, v]) => ({
        label: k.replace(/_/g, " "),
        val: typeof v === "object" ? JSON.stringify(v) : String(v),
      }));
      parts.push(renderModKpiCards(kpis));
    }
    const scalarEntries = [];
    const complexEntries = [];
    Object.entries(modData).forEach(([k, v]) => {
      if (k === "summary" && v && typeof v === "object" && !Array.isArray(v)) return;
      if (v === null || typeof v === "string" || typeof v === "number" || typeof v === "boolean") {
        scalarEntries.push([k, v]);
      } else {
        complexEntries.push([k, v]);
      }
    });
    if (scalarEntries.length) {
      parts.push(`<div class="module-kv-grid">${scalarEntries.map(([k, v]) => `<div class="kpi-card" style="cursor:default"><div class="kpi-label">${esc(k.replace(/_/g, " "))}</div><div class="kpi-value" style="font-size:18px">${esc(String(v))}</div></div>`).join("")}</div>`);
    }
    complexEntries.forEach(([k, v]) => {
      const title = k.replace(/_/g, " ");
      let inner = "";
      if (Array.isArray(v)) {
        if (v.length && typeof v[0] === "object" && v[0] !== null && !Array.isArray(v[0])) {
          inner = renderGenericObjectTable(v, `mod:${modName}:${k}`);
        } else if (v.length) {
          inner = `<div style="display:flex;flex-wrap:wrap;gap:6px">${v.map((it) => `<span class="pill pill-mono">${esc(String(it))}</span>`).join("")}</div>`;
        } else {
          inner = `<div class="empty-state">${esc(t("modules.generic.empty_list"))}</div>`;
        }
      } else {
        inner = `<pre class="module-json-pre"><code>${esc(JSON.stringify(v, null, 2))}</code></pre>`;
      }
      parts.push(`<div class="panel" style="margin-bottom:12px" data-collapse-key="module:${esc(modName)}:${esc(k)}"><h3 class="section-heading"><span>${esc(title)}</span><span class="pill pill-mono">${Array.isArray(v) ? esc(t("modules.generic.items_count", { count: v.length })) : esc(t("modules.generic.object_type"))}</span></h3>${inner}</div>`);
    });
    return parts.join("") || `<div class="panel"><div class="empty-state">${esc(t("modules.generic.no_items"))}</div></div>`;
  }

  function buildModuleViewHtml(modName, snap) {
    const s = snap || SNAP || {};
    const mod = String(modName || "").trim();
    const metaMods = (s.meta && Array.isArray(s.meta.enabled_modules)) ? s.meta.enabled_modules : [];
    const dataMods = (s.modules && typeof s.modules === "object") ? Object.keys(s.modules) : [];
    const mods = Array.from(
      new Set([
        ...metaMods,
        ...dataMods,
        ...(s.reasoning ? ["theory"] : []),
        ...(RUNTIME && RUNTIME.autopilot_status_api ? ["autopilot"] : []),
      ].filter(Boolean))
    );
    const modSelectorHtml = mods.length > 1
      ? `<div class="segmented" role="group" aria-label="${esc(t("modules.switch_aria"))}">
          ${mods.map((m) => `<button type="button" data-switch-mod="${esc(m)}" aria-pressed="${m === mod}">${esc(formatModuleLabel(m))}</button>`).join("")}
        </div>`
      : "";

    const modData = (s.modules && s.modules[mod]) || null;
    let bodyHtml = "";
    if (mod === "autopilot") {
      bodyHtml = renderAutopilotModuleBody(state.autopilotData);
    } else if (!modData && mod !== "theory") {
      bodyHtml = `<div class="panel"><div class="empty-state">${esc(t("modules.generic.enabled_in_config", { module: mod }))}</div></div>`;
    } else if (mod === "lean") {
      bodyHtml = renderLeanModuleBody(modData);
    } else if (mod === "experiments") {
      bodyHtml = renderExperimentsModuleBody(modData);
    } else if (mod === "releases") {
      bodyHtml = renderReleasesModuleBody(modData);
    } else if (mod === "ops") {
      bodyHtml = renderOpsModuleBody(modData);
    } else if (mod === "github_bridge") {
      bodyHtml = renderGithubBridgeModuleBody(modData, s);
    } else {
      bodyHtml = renderGenericModuleBody(mod, modData);
    }

    return `
      <div class="toolbar">
        <div class="toolbar-group">
          <strong style="font-size:15px">${esc(formatModuleLabel(mod))}</strong>
          <span class="pill pill-mono">module:${esc(mod)}</span>
        </div>
        ${modSelectorHtml}
      </div>
      ${bodyHtml}
    `;
  }

  function renderModuleView(modName, containerEl, snap, helpers) {
    const el = containerEl || document.getElementById("panel-module");
    if (!el) return false;
    const s = snap || SNAP || {};
    const h = helpers || {};
    const mod = String(modName || "").trim();

    if (mod === "theory" && s.reasoning) {
      if (typeof h.renderReasoning === "function") h.renderReasoning(el);
      else renderReasoning(el);
      return true;
    }

    if (mod === "autopilot") {
      const activeRepo = getActiveRepoId();
      if (
        RUNTIME.autopilot_status_api &&
        state.autopilotRepo !== activeRepo &&
        !state.autopilotLoading &&
        !state.autopilotError
      ) {
        void fetchAutopilotStatus(false);
      }
    }

    el.innerHTML = buildModuleViewHtml(mod, s);

    if (mod === "autopilot") {
      bindAutopilotModuleEvents(el);
    }

    el.querySelectorAll("[data-switch-mod]").forEach((b) => {
      b.addEventListener("click", () => {
        state.activeModule = b.dataset.switchMod;
        if (typeof h.setTab === "function") h.setTab("module");
        else setTab("module");
      });
    });

    el.querySelectorAll("[data-mod-sort]").forEach((th) => {
      th.addEventListener("click", () => {
        const key = th.dataset.modSort;
        const col = th.dataset.col;
        if (!key || !col) return;
        const cur = (state.moduleTableSorts && state.moduleTableSorts[key]) || {};
        const nextDir = cur.col === col && cur.dir === "asc" ? "desc" : "asc";
        if (!state.moduleTableSorts) state.moduleTableSorts = {};
        state.moduleTableSorts[key] = { col, dir: nextDir };
        renderModuleView(mod, el, s, h);
      });
    });

    return true;
  }

  if (_HAS_WINDOW) {
    window.__EOS_RENDER_PROGRESS_MAP__ = renderProgressMap;
    window.__EOS_RENDER_MODULE__ = renderModuleView;
  }

  function renderReasoning(targetEl) {
    const el = targetEl || document.getElementById("panel-module") || document.getElementById("panel-reasoning");
    if (!el || !SNAP.reasoning) return;
    const R = SNAP.reasoning;
    const nodes = R.nodes || [];
    const edges = R.edges || [];
    const byKey = new Map(nodes.map((n) => [n.key, n]));
    const c = R.counts || {};
    const q = (state.reasonQuery || state.globalQuery || "").trim();
    const hit = (k) => {
      const n = byKey.get(k);
      return !q || matchesQuery(`${k} ${n ? n.title : ""}`, q);
    };

    const nodeBtn = (k) => {
      const n = byKey.get(k);
      const label = n ? `${n.id}${n.title ? ": " + n.title : ""}` : k;
      const pill = n ? `<span class="pill ${REASON_STATE_PILL[n.state] || ""}">${esc(n.state.replace("_", " "))}</span>` : "";
      return `<button type="button" class="btn btn-sm" data-reason-select="${esc(k)}" title="${esc(k)}">${esc(n ? n.kind : "")} ${esc(label.length > 70 ? label.slice(0, 69) + "…" : label)}</button> ${pill}`;
    };
    const openBtn = (k) => {
      const n = byKey.get(k);
      if (!n) return "";
      if (n.kind === "card") return `<button type="button" class="btn btn-sm" data-open-item="${esc(n.epic + "/" + n.id)}">${esc(t("modules.theory.open_card"))}</button>`;
      if (n.kind === "decision") return `<button type="button" class="btn btn-sm" data-open-decision="${esc(n.epic + "/" + n.id)}">${esc(t("modules.theory.open_decision"))}</button>`;
      return `<button type="button" class="btn btn-sm" data-kpi-jump="knowledge" data-reason-kg="${esc(k)}">${esc(t("modules.theory.in_kg"))}</button>`;
    };

    const kpis = [
      [t("modules.theory.kpi_links"), c.links],
      [t("modules.theory.kpi_live_heads"), c.live_heads],
      [t("modules.theory.kpi_dead_heads"), c.dead_heads],
      [t("modules.theory.kpi_refuted"), c.refuted],
      [t("modules.theory.kpi_contested"), c.contested],
      [t("modules.theory.kpi_undermined"), c.undermined],
      [t("modules.theory.kpi_stale_premise"), c.stale_premise],
      [t("modules.theory.kpi_errors"), c.errors],
    ]
      .map(([label, v]) => `<div class="kpi-card"><div class="kpi-label">${esc(label)}</div><div class="kpi-value">${esc(String(v || 0))}</div></div>`)
      .join("");

    const legend = Object.entries(REASON_COLORS)
      .map(([rel, col]) => `<span style="display:inline-flex;align-items:center;gap:4px;margin-right:12px"><svg width="26" height="8"><line x1="0" y1="4" x2="26" y2="4" stroke="${col}" stroke-width="2"${REASON_DASH[rel] || ""}/></svg>${esc(rel)}</span>`)
      .join("");

    const problems = (R.errors || []).map((e) => `<div class="pill pill-danger" style="display:block;margin:2px 0;white-space:normal">${esc(e)}</div>`).join("");
    const cautions = (R.warnings || []).map((w) => `<div class="pill pill-held" style="display:block;margin:2px 0;white-space:normal">${esc(w)}</div>`).join("");

    const headRows = (R.heads || [])
      .filter((h) => h.versions.some(hit))
      .map((h) => {
        const chain = h.versions.slice().reverse().map((k) => (k === h.head ? `<strong>${nodeBtn(k)}</strong>` : nodeBtn(k))).join(' <span style="color:#9333ea">→</span> ');
        return `<div class="list-row" style="padding:6px 0;border-bottom:1px solid var(--border)"><span class="pill ${h.live ? "pill-live" : "pill-danger"}">${h.live ? esc(t("modules.theory.badge_live")) : esc(t("modules.theory.badge_dead"))}</span> ${chain}</div>`;
      })
      .join("");

    const con = R.contested || {};
    const section = (title, rows, detail) =>
      `<div style="margin:8px 0"><strong>${esc(title)} (${rows.length})</strong>${
        rows.length
          ? rows.filter((r) => hit(r.key)).map((r) => `<div style="padding:3px 0">${nodeBtn(r.key)} <span style="font-size:12px;color:var(--text-secondary)">${detail(r)}</span></div>`).join("")
          : `<div style="font-size:12px;color:var(--text-muted)">${esc(t("common.none_lower"))}</div>`
      }</div>`;
    const keys = (xs) => (xs || []).map((k) => esc(k.split("/").slice(2).join("/"))).join(", ");
    const review =
      section(t("modules.theory.kpi_refuted"), con.refuted || [], (r) => (r.by && r.by.length ? t("modules.theory.detail_by", { keys: keys(r.by) }) : t("modules.theory.detail_verdict_refuted")) + (r.ignored && r.ignored.length ? " " + t("modules.theory.detail_ignored", { keys: keys(r.ignored) }) : "")) +
      section(t("modules.theory.kpi_contested"), con.contested || [], (r) => t("modules.theory.detail_contradicts", { keys: keys(r.with) })) +
      section(t("modules.theory.kpi_undermined"), con.undermined || [], (r) => t("modules.theory.detail_refuted_premise", { keys: keys(r.refuted_premises) })) +
      section(t("modules.theory.kpi_stale_premise"), con.stale_premise || [], (r) => t("modules.theory.detail_superseded_premise", { keys: keys(r.superseded_premises) }));

    // Chain explorer: premises upstream (supports / derives_from), conclusions downstream.
    const premisesOf = new Map();
    const conclusionsOf = new Map();
    const push = (m, k, v) => { if (!m.has(k)) m.set(k, []); m.get(k).push(v); };
    edges.forEach((e) => {
      if (e.rel === "supports") { push(premisesOf, e.to, { k: e.from, rel: "supports" }); push(conclusionsOf, e.from, { k: e.to, rel: "supports" }); }
      if (e.rel === "derives_from") { push(premisesOf, e.from, { k: e.to, rel: "derives_from" }); push(conclusionsOf, e.to, { k: e.from, rel: "derives_from" }); }
    });
    if (!state.reasonSelected || !byKey.has(state.reasonSelected)) state.reasonSelected = nodes.length ? nodes[0].key : null;
    const sel = state.reasonSelected;
    const tree = (start, m, dir) => {
      const out = [];
      const seen = new Set([start]);
      const walk = (k, depth) => {
        (m.get(k) || []).forEach((x) => {
          const col = REASON_COLORS[x.rel];
          out.push(`<div style="padding:2px 0 2px ${depth * 18}px"><span class="pill pill-mono" style="color:${col}">${dir === "up" ? "←" : "→"} ${esc(x.rel)}</span> ${nodeBtn(x.k)}</div>`);
          if (!seen.has(x.k) && depth < 40) { seen.add(x.k); walk(x.k, depth + 1); }
        });
      };
      walk(start, 0);
      return out.length ? out.join("") : `<div style="font-size:12px;color:var(--text-muted)">${esc(t("common.none_lower"))}</div>`;
    };
    let explorer = `<div class="empty-state">${esc(t("modules.theory.no_links"))}</div>`;
    if (sel) {
      const n = byKey.get(sel);
      const other = edges.filter((e) => (e.from === sel || e.to === sel) && !["supports", "derives_from"].includes(e.rel));
      const latest = (n.flags && n.flags.superseded) ? `<div style="margin:6px 0">${esc(t("modules.theory.latest_version"))}: ${n.flags.superseded.head ? nodeBtn(n.flags.superseded.head) : `<span class="pill pill-danger">${esc(t("modules.theory.no_single_head", { walk: n.flags.superseded.walk }))}</span>`}</div>` : "";
      explorer = `
        <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">${nodeBtn(sel)} ${openBtn(sel)}</div>
        ${latest}
        <div style="margin-top:8px"><strong>${esc(t("modules.theory.rests_on"))}</strong>${tree(sel, premisesOf, "up")}</div>
        <div style="margin-top:8px"><strong>${esc(t("modules.theory.leads_to"))}</strong>${tree(sel, conclusionsOf, "down")}</div>
        <div style="margin-top:8px"><strong>${esc(t("modules.theory.other_links"))}</strong>${
          other.length
            ? other.map((e) => `<div style="padding:2px 0"><span class="pill pill-mono" style="color:${REASON_COLORS[e.rel]}">${esc(e.from === sel ? e.rel : t("modules.theory.rel_from", { rel: e.rel }))}</span> ${nodeBtn(e.from === sel ? e.to : e.from)}</div>`).join("")
            : `<div style="font-size:12px;color:var(--text-muted)">${esc(t("common.none_lower"))}</div>`
        }</div>`;
    }
    const options = nodes
      .filter((n) => hit(n.key))
      .map((n) => `<option value="${esc(n.key)}" ${n.key === sel ? "selected" : ""}>${esc(n.kind + " " + n.epic + "/" + n.id + (n.title ? ": " + n.title.slice(0, 60) : ""))}</option>`)
      .join("");

    el.innerHTML = `
      <div class="toolbar"><div class="toolbar-group">
        <input type="search" id="reasonSearch" placeholder="${esc(t("modules.theory.search_placeholder"))}" value="${esc(state.reasonQuery || "")}" style="min-width:240px">
        <select id="reasonSel" aria-label="${esc(t("modules.theory.item_select_aria"))}">${options}</select>
        <span style="font-size:12px;color:var(--text-secondary)">${legend}</span>
      </div></div>
      <div class="kpi-grid" style="grid-template-columns:repeat(8,minmax(0,1fr));margin:12px 0">${kpis}</div>
      ${problems ? `<div class="panel" style="margin-bottom:12px"><strong>${esc(t("modules.theory.relation_errors"))}</strong>${problems}</div>` : ""}
      ${cautions ? `<div class="panel" style="margin-bottom:12px"><strong>${esc(t("modules.theory.relation_warnings", { count: (R.warnings || []).length }))}</strong><div style="font-size:12px;color:var(--text-secondary)">${esc(t("modules.theory.relation_warnings_note"))}</div>${cautions}</div>` : ""}
      <div style="display:grid;grid-template-columns:minmax(0,1.2fr) minmax(0,1fr);gap:12px">
        <div>
          <div class="panel" style="margin-bottom:12px"><h3 style="margin:0 0 6px;font-size:15px">${esc(t("modules.theory.chain_explorer"))}</h3>${explorer}</div>
          <div class="panel"><h3 style="margin:0 0 6px;font-size:15px">${esc(t("modules.theory.latest_versions"))}</h3>${headRows || `<div style="font-size:12px;color:var(--text-muted)">${esc(t("modules.theory.no_chains"))}</div>`}</div>
        </div>
        <div class="panel"><h3 style="margin:0 0 6px;font-size:15px">${esc(t("modules.theory.needs_review"))}</h3>
          <div style="font-size:12px;color:var(--text-secondary)">${esc(t("modules.theory.derived_states_note"))}</div>${review}</div>
      </div>`;

    const search = document.getElementById("reasonSearch");
    search.addEventListener("input", (e) => { state.reasonQuery = e.target.value; renderReasoning(); const s2 = document.getElementById("reasonSearch"); s2.focus(); s2.setSelectionRange(s2.value.length, s2.value.length); });
    document.getElementById("reasonSel").addEventListener("change", (e) => { state.reasonSelected = e.target.value; renderReasoning(); });
    el.querySelectorAll("[data-reason-select]").forEach((b) => b.addEventListener("click", () => { state.reasonSelected = b.dataset.reasonSelect; renderReasoning(); }));
    el.querySelectorAll("[data-reason-kg]").forEach((b) => b.addEventListener("click", () => { state.kgSelectedNodeId = b.dataset.reasonKg; }));
  }

  // --- Dynamic Board & Swarms tab (shown when presence, messages, reservations, sentinels, orchestrator, or writable API exist) ---
  function syncBoardTab() {
    const existing = document.getElementById("tab-board");
    const topInboxBtn = document.getElementById("topInboxBtn");
    if (!hasBoardTab()) {
      if (existing) existing.remove();
      const panel = document.getElementById("panel-board");
      if (panel) panel.remove();
      if (topInboxBtn) topInboxBtn.hidden = true;
      return;
    }
    if (!existing) {
      const anchor = document.getElementById("tab-chronology") || document.getElementById("tab-audit");
      const btn = document.createElement("button");
      btn.className = "tab-btn";
      btn.setAttribute("role", "tab");
      btn.id = "tab-board";
      btn.setAttribute("aria-selected", String(state.tab === "board"));
      btn.setAttribute("aria-controls", "panel-board");
      btn.dataset.tab = "board";
      btn.innerHTML = `<span data-i18n="tabs.board">${esc(t("tabs.board"))}</span> <span class="tab-count" id="count-board">0</span><span class="tab-unread-dot" id="boardUnreadBadge" hidden>0</span>`;
      btn.addEventListener("click", () => setTab("board"));
      anchor.insertAdjacentElement("afterend", btn);

      const panel = document.createElement("section");
      panel.id = "panel-board";
      panel.className = state.tab === "board" ? "tab-panel active" : "tab-panel";
      panel.setAttribute("role", "tabpanel");
      panel.setAttribute("aria-labelledby", "tab-board");
      const panelAnchor = document.getElementById("panel-chronology") || document.getElementById("panel-audit");
      panelAnchor.insertAdjacentElement("afterend", panel);
    }
    const b = SNAP.board || {};
    const pres = Array.isArray(b.presence) ? b.presence : [];
    const msgs = Array.isArray(b.messages) ? b.messages : [];
    const badgeCount = pres.length || msgs.length;
    const countEl = document.getElementById("count-board");
    if (countEl) countEl.textContent = String(badgeCount);

    const effAtt = getEffectiveHumanAttentionState();
    const unreadHuman = effAtt.unreadCount;
    for (const badgeId of ["boardUnreadBadge", "topInboxUnreadBadge"]) {
      const unreadEl = document.getElementById(badgeId);
      if (unreadEl) {
        unreadEl.hidden = unreadHuman <= 0;
        if (unreadHuman > 0) {
          unreadEl.textContent = String(unreadHuman);
          unreadEl.title = t("board.unread_human_title", { count: unreadHuman });
        }
      }
    }
    if (topInboxBtn) {
      topInboxBtn.hidden = false;
      if (!topInboxBtn.dataset.boundInboxJump) {
        topInboxBtn.dataset.boundInboxJump = "1";
        topInboxBtn.addEventListener("click", () => {
          state.humanAttentionCollapsed = false;
          setTab("board", true);
          requestAnimationFrame(() => {
            const panel = document.getElementById("boardHumanAttentionPanel");
            if (panel) {
              panel.scrollIntoView({ behavior: "smooth", block: "center" });
              panel.classList.add("inbox-focus-pulse");
              setTimeout(() => panel.classList.remove("inbox-focus-pulse"), 1400);
            }
          });
        });
      }
    }
  }

  function hasFinopsTab() {
    return Boolean(RUNTIME.finops_leaderboard_api);
  }

  function syncFinopsTab() {
    if (!_HAS_DOCUMENT) return;
    const existing = document.getElementById("tab-finops");
    if (!hasFinopsTab()) {
      if (existing) existing.remove();
      const panel = document.getElementById("panel-finops");
      if (panel) panel.remove();
      return;
    }
    if (!existing) {
      const anchor = document.getElementById("tab-board") || document.getElementById("tab-chronology") || document.getElementById("tab-audit");
      if (anchor && typeof anchor.insertAdjacentElement === "function") {
        const btn = document.createElement("button");
        btn.className = "tab-btn";
        btn.setAttribute("role", "tab");
        btn.id = "tab-finops";
        btn.setAttribute("aria-selected", String(state.tab === "finops"));
        btn.setAttribute("aria-controls", "panel-finops");
        btn.dataset.tab = "finops";
        const span = document.createElement("span");
        span.setAttribute("data-i18n", "tabs.finops");
        span.textContent = t("tabs.finops");
        btn.appendChild(span);
        btn.addEventListener("click", () => setTab("finops"));
        anchor.insertAdjacentElement("afterend", btn);
      }
    }
    if (!document.getElementById("panel-finops")) {
      const panelAnchor = document.getElementById("panel-board") || document.getElementById("panel-chronology") || document.getElementById("panel-audit");
      if (panelAnchor && typeof panelAnchor.insertAdjacentElement === "function") {
        const panel = document.createElement("section");
        panel.id = "panel-finops";
        panel.className = state.tab === "finops" ? "tab-panel active" : "tab-panel";
        panel.setAttribute("role", "tabpanel");
        panel.setAttribute("aria-labelledby", "tab-finops");
        panelAnchor.insertAdjacentElement("afterend", panel);
      }
    }
  }

  function formatRelativeAge(seconds) {
    if (typeof seconds !== "number" || !Number.isFinite(seconds)) return t("time.just_now");
    if (seconds < 60) return t("time.seconds_ago", { count: Math.max(0, Math.round(seconds)) });
    if (seconds < 3600) return t("time.minutes_ago", { count: Math.round(seconds / 60) });
    return t("time.hours_ago", { count: (seconds / 3600).toFixed(1) });
  }

  function formatRemainingTtl(seconds) {
    if (typeof seconds !== "number" || !Number.isFinite(seconds) || seconds <= 0) return t("time.expired");
    if (seconds < 60) return t("time.seconds_left", { count: Math.round(seconds) });
    if (seconds < 3600) return t("time.minutes_left", { count: Math.round(seconds / 60) });
    return t("time.hours_left", { count: (seconds / 3600).toFixed(1) });
  }

  function findItemUidByCardRef(epicId, cardId) {
    if (!cardId) return null;
    if (epicId && SNAP_IDX.itemsByEpicAndId.has(`${epicId}/${cardId}`)) {
      return SNAP_IDX.itemsByEpicAndId.get(`${epicId}/${cardId}`).uid;
    }
    if (SNAP_IDX.itemsById.has(cardId)) {
      return SNAP_IDX.itemsById.get(cardId).uid;
    }
    const items = SNAP.items || [];
    if (epicId) {
      const exact = items.find((it) => it.item_kind === "card" && it.epic_id === epicId && it.id === cardId);
      if (exact) return exact.uid;
    }
    const byId = items.find((it) => it.item_kind === "card" && it.id === cardId);
    return byId ? byId.uid : null;
  }

  function updateGlobalTrustAlertBanner() {
    const host = document.getElementById("globalTrustAlertBanner");
    if (!host) return;
    const trustSummary = SNAP && SNAP.board ? SNAP.board.trust_summary : null;
    const forcedRo = Boolean(
      RUNTIME.untrusted_forced_readonly ||
      (SNAP && SNAP.meta && SNAP.meta.untrusted_forced_readonly)
    );
    const trustWarnings = Array.isArray(RUNTIME.trust_warnings) && RUNTIME.trust_warnings.length
      ? RUNTIME.trust_warnings
      : (SNAP && SNAP.meta && Array.isArray(SNAP.meta.trust_warnings) ? SNAP.meta.trust_warnings : []);
    const hasTrustIssue = Boolean(trustSummary && !trustSummary.ok);
    if (!hasTrustIssue && !forcedRo) {
      host.innerHTML = "";
      host.hidden = true;
      return;
    }
    const parts = [];
    if (forcedRo) {
      parts.push(`<div class="board-trust-alert-banner" role="alert">
        <div style="flex:1 1 320px">
          <strong>🔒 ${esc(t("trust.ro_banner_title"))}</strong>
          <div style="font-size:12.5px;margin-top:4px">
            ${esc(t("trust.ro_banner_desc", { repo: getActiveRepoId() }))}
          </div>
          ${trustWarnings.length ? `<ul class="trust-alert-list">${trustWarnings.map((w) => `<li>${esc(w)}</li>`).join("")}</ul>` : ""}
          <div class="trust-alert-meta">${esc(t("trust.ro_banner_cmd_prefix"))} <code>eos verify-repo --strict</code> ${esc(t("trust.ro_banner_cmd_suffix"))}</div>
        </div>
        ${hasBoardTab() ? `<button type="button" class="btn btn-danger btn-sm" data-open-trust-governance>${esc(t("trust.inspect_btn"))}</button>` : ""}
      </div>`);
    }
    if (hasTrustIssue) {
      parts.push(renderTrustAlertBannerHtml(trustSummary));
    }
    host.innerHTML = parts.join("");
    host.hidden = false;
    host.querySelectorAll("[data-open-trust-governance]").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (typeof openGovernanceModal === "function") openGovernanceModal();
      });
    });
  }

  function renderManifestSkewHintHtml(findings) {
    const list = Array.isArray(findings) ? findings : [];
    const hasSkew = list.some((f) => /OFFICIAL_MANIFEST\.json/i.test(String(f || "")));
    if (!hasSkew) return "";
    return `<div class="trust-alert-meta" style="margin-top:6px">
      <strong>${esc(t("trust.skew_hint_title"))}</strong> ${esc(t("trust.skew_hint_body"))} <code>scripts/install.py --destination &lt;repo&gt; --upgrade</code> / <code>scripts/install_global.py --upgrade</code> / <code>eos verify-repo --strict</code>.
    </div>`;
  }

  function renderTrustAlertBannerHtml(trustSummary) {
    if (!trustSummary || trustSummary.ok) return "";
    const findings = Array.isArray(trustSummary.critical_findings) ? trustSummary.critical_findings : [];
    const critCount = Number(trustSummary.critical_count || findings.length || 0);
    const officialUrl = String(trustSummary.official_eos_url || "https://github.com/novaspivack/eos");
    const safeOfficial = safeUrl(officialUrl);
    const listHtml = findings.length
      ? `<ul class="trust-alert-list">${findings.map((f) => `<li>${esc(f)}</li>`).join("")}</ul>`
      : `<div style="font-size:12.5px;margin-top:4px">${esc(t("trust.critical_fallback_desc"))} <code>eos verify-repo --strict</code></div>`;
    const skewHintHtml = renderManifestSkewHintHtml(findings);
    return `<div class="board-trust-alert-banner" role="alert">
      <div style="flex:1 1 320px">
        <strong>🚨 ${esc(t("trust.security_alert_title"))}${critCount ? ` (${esc(t("trust.critical_count_parens", { count: critCount }))})` : ""}</strong>
        ${listHtml}
        ${skewHintHtml}
        <div class="trust-alert-meta">
          ${esc(t("trust.verify_official_prefix"))} (${safeOfficial ? `<a href="${esc(safeOfficial)}" target="_blank" rel="noopener noreferrer">${esc(officialUrl)}</a>` : `<code>${esc(officialUrl)}</code>`}) · <code>eos verify-repo --strict</code>
        </div>
      </div>
      <button type="button" class="btn btn-danger btn-sm" data-open-trust-governance>${esc(t("trust.inspect_btn"))}</button>
    </div>`;
  }

  function renderPauseBannerHtml(control) {
    if (!control || !control.paused) return "";
    const who = control.paused_by || getLocalHandle();
    const reason = control.reason || t("board.pause_default_reason");
    const ts = control.paused_at ? ` · ${control.paused_at}` : "";
    return `<div class="board-pause-banner" role="alert">
      <div>
        <strong>⏸ ${esc(t("board.paused_by_heading", { actor: String(who).toUpperCase() }))}</strong><span style="font-size:12px;color:var(--text-secondary)">${esc(ts)}</span>
        <div style="font-size:13px;margin-top:3px;color:var(--text-primary)">${esc(reason)}</div>
        <div style="font-size:11.5px;color:var(--text-secondary);margin-top:2px">${esc(t("board.pause_banner_note"))}</div>
      </div>
      ${
        RUNTIME.writable && RUNTIME.board_resume_api
          ? `<button type="button" class="btn btn-ok btn-sm" data-open-board-resume>▶ ${esc(t("board.resume_metaswarms"))}</button>`
          : ""
      }
    </div>`;
  }

  async function reclaimCardRequest(epicId, cardId, forceFlag) {
    if (!RUNTIME.writable || !RUNTIME.card_reclaim_api) {
      showToast(t("board.reclaim_writable_required"), "warn");
      return false;
    }
    try {
      const { res, data } = await apiPostJson(RUNTIME.card_reclaim_api, {
        epic_id: epicId,
        card_id: cardId,
        by: getLocalHandle(),
        force: Boolean(forceFlag),
        reason: "Reclaimed from EOS Dashboard",
      });
      if (res.status === 409 && data && data.error === "card_healthy" && !forceFlag) {
        if (window.confirm(`${data.message || t("board.reclaim_healthy_msg")}\n\n${t("board.reclaim_force_prompt")}`)) {
          return await reclaimCardRequest(epicId, cardId, true);
        }
        return false;
      }
      if (!res.ok) {
        showToast(data.message || data.error || t("board.reclaim_failed"), "error");
        return false;
      }
      await _applyControlResponse(data, epicId);
      return true;
    } catch (err) {
      showToast(t("board.reclaim_unreachable"), "error");
      return false;
    }
  }

  function openBoardPauseModal() {
    if (!RUNTIME.board_pause_api) {
      showToast(t("board.pause_writable_required"), "warn");
      return;
    }
    openInspector({
      title: t("board.pause_modal_title"),
      badgesHtml: `<span class="pill pill-danger">${esc(t("board.pause_badge_emergency"))}</span><span class="pill pill-mono">.eos-board/control.json</span>`,
      bodyHtml: `
        <p style="margin-top:0;font-size:13px;color:var(--text-secondary)">
          ${esc(t("board.pause_modal_desc"))}
        </p>
        <form id="boardPauseForm" class="inline-form">
          <label style="font-size:12px;font-weight:600">${esc(t("board.pause_msg_label"))}
            <textarea name="message" required rows="3" placeholder="${esc(t("board.pause_msg_placeholder"))}"></textarea>
          </label>
          <div style="display:flex;gap:8px;justify-content:flex-end">
            <button type="button" class="btn btn-sm" id="boardPauseCancelBtn">${esc(t("common.cancel"))}</button>
            <button type="submit" class="btn btn-danger btn-sm">⏸ ${esc(t("board.pause_submit_btn"))}</button>
          </div>
        </form>
      `,
    });
    const cancelBtn = document.getElementById("boardPauseCancelBtn");
    if (cancelBtn) cancelBtn.addEventListener("click", () => inspectorDialog.close());
    const form = document.getElementById("boardPauseForm");
    if (form) {
      form.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        const fd = new FormData(form);
        const msg = String(fd.get("message") || "").trim();
        if (!msg) return;
        try {
          const { res, data } = await apiPostJson(RUNTIME.board_pause_api, { message: msg, by: getLocalHandle() });
          if (!res.ok) {
            showToast(data.message || data.error || t("board.pause_failed"), "error");
            return;
          }
          if (data.board) {
            SNAP.board = data.board;
            rebuildSnapIndex(SNAP);
          }
          inspectorDialog.close();
          updateHeader();
          renderActiveTab();
          showToast(t("board.pause_success"), "warn");
        } catch (err) {
          showToast(t("board.pause_unreachable"), "error");
        }
      });
    }
  }

  function openBoardResumeModal() {
    if (!RUNTIME.board_resume_api) {
      showToast(t("board.resume_writable_required"), "warn");
      return;
    }
    openInspector({
      title: t("board.resume_modal_title"),
      badgesHtml: `<span class="pill pill-ready">${esc(t("board.resume_badge"))}</span>`,
      bodyHtml: `
        <p style="margin-top:0;font-size:13px;color:var(--text-secondary)">
          ${esc(t("board.resume_modal_desc"))}
        </p>
        <form id="boardResumeForm" class="inline-form">
          <label style="font-size:12px;font-weight:600">${esc(t("board.resume_msg_label"))}
            <textarea name="message" rows="2" placeholder="${esc(t("board.resume_msg_placeholder"))}"></textarea>
          </label>
          <div style="display:flex;gap:8px;justify-content:flex-end">
            <button type="button" class="btn btn-sm" id="boardResumeCancelBtn">${esc(t("common.cancel"))}</button>
            <button type="submit" class="btn btn-ok btn-sm">▶ ${esc(t("board.resume_submit_btn"))}</button>
          </div>
        </form>
      `,
    });
    const cancelBtn = document.getElementById("boardResumeCancelBtn");
    if (cancelBtn) cancelBtn.addEventListener("click", () => inspectorDialog.close());
    const form = document.getElementById("boardResumeForm");
    if (form) {
      form.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        const fd = new FormData(form);
        const msg = String(fd.get("message") || "").trim();
        try {
          const { res, data } = await apiPostJson(RUNTIME.board_resume_api, { message: msg, by: getLocalHandle() });
          if (!res.ok) {
            showToast(data.message || data.error || t("board.resume_failed"), "error");
            return;
          }
          if (data.board) {
            SNAP.board = data.board;
            rebuildSnapIndex(SNAP);
          }
          inspectorDialog.close();
          updateHeader();
          renderActiveTab();
          showToast(t("board.resume_success"), "success");
        } catch (err) {
          showToast(t("board.resume_unreachable"), "error");
        }
      });
    }
  }

  function openBoardMessageDrawer(msg) {
    if (!msg) return;
    const b = SNAP.board || {};
    const ident = getLocalIdentity();
    const tid = msg.thread_id || msg.id;
    const allMsgs = Array.isArray(b.messages) ? b.messages : [];
    const threadMsgs = allMsgs.filter((m) => (m.thread_id || m.id) === tid && m.id !== msg.id);
    const linkedUid = msg.card ? findItemUidByCardRef(msg.epic, msg.card) : null;
    const kind = String(msg.kind || "note").toLowerCase();
    const reasons = Array.isArray(msg.attention_reasons) ? msg.attention_reasons : [];
    const msgActionable = isActionableBoardMessage(msg);
    const intentPill = msgActionable
      ? `<span class="pill pill-intent-action">${esc(t("board.intent_action"))}</span>`
      : `<span class="pill pill-intent-fyi">${esc(t("board.intent_fyi"))}</span>`;
    const localReadSet = !RUNTIME.writable ? getLocalReadAttSet() : new Set();
    const isEffectiveUnread = Boolean(msg.unread) && (RUNTIME.writable || !localReadSet.has(String(msg.id || "")));
    const badgesHtml = [
      `<span class="pill pill-kind-${esc(kind)}">${esc(kind)}</span>`,
      intentPill,
      `<span class="pill pill-mono">${esc(msg.from_agent || "agent")} → ${esc(msg.to || "@all")}</span>`,
      msg.card ? `<span class="pill pill-mono">${esc(msg.card)}</span>` : "",
      isEffectiveUnread ? `<span class="pill pill-held">${esc(t("board.unread"))}</span>` : "",
      ...reasons.map((r) => `<span class="pill ${r === "escalation" || r === "needs_human" ? "pill-danger" : "pill-mono"}">${esc(r)}</span>`),
    ].filter(Boolean).join("");

    const threadHtml = threadMsgs.length
      ? `<div class="section-heading" style="margin-top:8px">${esc(t("board.thread_history", { count: threadMsgs.length + 1 }))}</div>
         <div class="msg-thread-stack">
           ${threadMsgs.map((tm) => `<div class="board-msg-card is-kind-${esc(String(tm.kind || "note").toLowerCase())}">
             <div class="board-msg-head">
               <div class="board-msg-meta"><strong>${esc(tm.from_agent)}</strong> <span style="color:var(--text-muted)">→</span> <span class="pill pill-mono">${esc(tm.to || "@all")}</span></div>
               <div class="board-msg-meta"><span>${esc(tm.ts || "")}</span></div>
             </div>
             <div class="board-msg-body" style="white-space:pre-wrap">${esc(tm.message || "")}</div>
           </div>`).join("")}
         </div>`
      : "";

    const replyFormHtml = RUNTIME.writable && RUNTIME.board_post_api
      ? `<form id="drawerBoardReplyForm" class="panel" style="margin-top:12px">
           <h3 class="section-heading" style="margin-top:0">${esc(t("board.reply_in_thread"))} <span class="pill pill-mono">${esc(t("board.to_handle", { handle: msg.from_agent || "all" }))}</span></h3>
           <div class="form-field">
             <label for="drawerBoardReplyText">${esc(t("board.message_label"))}</label>
             <textarea id="drawerBoardReplyText" name="message" class="spacious-textarea" rows="6" required placeholder="${esc(t("board.reply_placeholder"))}"></textarea>
           </div>
           <div style="display:flex;gap:8px;justify-content:flex-end;margin-top:10px">
             <button type="submit" class="btn btn-primary">${esc(t("board.send_reply"))}</button>
           </div>
         </form>`
      : "";

    openInspector({
      title: `${t("board.message_from", { agent: msg.from_agent || "agent" })}${msg.card ? " · " + msg.card : ""}`,
      badgesHtml,
      bodyHtml: `
        <div class="meta-grid">
          <div><div class="meta-label">${esc(t("board.meta_msg_id"))}</div><div class="meta-val"><button type="button" class="pill pill-mono msg-id-copy-btn" data-copy-msg-id="${esc(msg.id || "")}" title="${esc(t("board.copy_msg_id_title"))}">${esc(msg.id || "—")} ⧉</button></div></div>
          <div><div class="meta-label">${esc(t("board.meta_from"))}</div><div class="meta-val">${esc(msg.from_agent || "—")}</div></div>
          <div><div class="meta-label">${esc(t("board.meta_to"))}</div><div class="meta-val">${esc(msg.to || "@all")}</div></div>
          <div><div class="meta-label">${esc(t("board.meta_timestamp"))}</div><div class="meta-val">${esc(msg.ts || "—")}</div></div>
          <div><div class="meta-label">${esc(t("board.meta_tool_host"))}</div><div class="meta-val">${esc([msg.from_tool, msg.from_host].filter(Boolean).join(" · ") || "—")}</div></div>
          ${msg.epic ? `<div><div class="meta-label">${esc(t("common.epic"))}</div><div class="meta-val">${esc(msg.epic)}</div></div>` : ""}
          ${msg.card ? `<div><div class="meta-label">${esc(t("common.card"))}</div><div class="meta-val">${esc(msg.card)}</div></div>` : ""}
        </div>
        <div class="section-heading">${esc(t("board.full_message"))}</div>
        <div class="msg-reader-box">${esc(msg.message || "")}</div>
        ${(msg.paths || []).length ? `<div class="meta-chip-list" style="margin-bottom:14px">${msg.paths.map((p) => `<span class="pill pill-mono">${esc(p)}</span>`).join("")}</div>` : ""}
        <div class="toolbar-group" style="margin-bottom:14px;flex-wrap:wrap">
          ${linkedUid ? `<button type="button" class="btn btn-primary btn-sm" id="drawerOpenLinkedCardBtn">${esc(t("board.open_card_btn", { card: msg.card }))}</button>` : ""}
          ${isEffectiveUnread ? `<button type="button" class="btn btn-sm" id="drawerAckMsgBtn" title="${esc(RUNTIME.writable ? t("board.mark_read_writable_title") : t("board.mark_read_ro_title"))}">✓ ${esc(t("board.mark_read"))}</button>` : ""}
        </div>
        ${threadHtml}
        ${replyFormHtml}
      `,
    });

    const openCardBtn = document.getElementById("drawerOpenLinkedCardBtn");
    if (openCardBtn && linkedUid) {
      openCardBtn.addEventListener("click", () => openItemInspector(linkedUid));
    }
    const ackMsgBtn = document.getElementById("drawerAckMsgBtn");
    if (ackMsgBtn) {
      ackMsgBtn.addEventListener("click", async () => {
        const ok = await markHumanAttentionRead(msg.id, { skipRender: false });
        if (ok) {
          renderActiveTab();
          inspectorDialog.close();
        }
      });
    }
    const replyForm = document.getElementById("drawerBoardReplyForm");
    if (replyForm) {
      replyForm.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        const txt = String(document.getElementById("drawerBoardReplyText")?.value || "").trim();
        if (!txt) return;
        const { res, data } = await apiPostJson(RUNTIME.board_post_api, {
          from_agent: ident.handle || "owner",
          uid: ident.uid || "",
          to: `@${msg.from_agent || "all"}`,
          kind: kind === "question" ? "answer" : "note",
          reply_to: msg.id,
          thread_id: tid,
          epic: msg.epic || "",
          card: msg.card || "",
          sender_type: ident.role === "leader" ? "human_owner" : "human_collaborator",
          message: txt,
        });
        if (!res.ok) {
          showToast(data.message || data.error || t("board.reply_post_failed"), "error");
          return;
        }
        if (data.board) SNAP.board = data.board;
        rebuildSnapIndex(SNAP);
        updateHeader();
        renderActiveTab();
        inspectorDialog.close();
        showToast(t("board.reply_posted"), "success");
      });
    }
  }

  function openOwnerInboxDrawer(entry) {
    if (!entry) return;
    const linkedUid = entry.card ? findItemUidByCardRef(entry.epic_id, entry.card) : null;
    const isPending = String(entry.status || "").toLowerCase() === "pending";
    openInspector({
      title: `${t("board.owner_inbox_directive")} · ${entry.id || ""}`,
      badgesHtml: [
        `<span class="pill pill-mono">${esc(entry.id || "")}</span>`,
        `<span class="pill ${isPending ? "pill-held" : "pill-done"}">${esc(statusLabel(entry.status || "pending"))}</span>`,
        `<span class="pill">${esc(entry.kind || "directive")}</span>`,
        entry.approval ? `<span class="pill pill-mono">${esc(entry.approval)}</span>` : "",
      ].filter(Boolean).join(""),
      bodyHtml: `
        <div class="meta-grid">
          <div><div class="meta-label">${esc(t("common.epic"))}</div><div class="meta-val">${esc(entry.epic_id || "—")}</div></div>
          <div><div class="meta-label">${esc(t("common.card"))}</div><div class="meta-val">${esc(entry.card || t("board.epic_wide"))}</div></div>
          <div><div class="meta-label">${esc(t("board.meta_created"))}</div><div class="meta-val">${esc(entry.created || "—")}</div></div>
          <div><div class="meta-label">${esc(t("board.meta_source"))}</div><div class="meta-val">${esc(entry.source || "shared")}</div></div>
          ${entry.scope ? `<div><div class="meta-label">${esc(t("board.meta_scope"))}</div><div class="meta-val">${esc(entry.scope)}</div></div>` : ""}
          ${entry.acked_by ? `<div><div class="meta-label">${esc(t("board.meta_acked_by"))}</div><div class="meta-val">${esc(entry.acked_by)}</div></div>` : ""}
        </div>
        <div class="section-heading">${esc(t("board.full_directive"))}</div>
        <div class="msg-reader-box">${esc(entry.message || "")}</div>
        <div class="toolbar-group" style="flex-wrap:wrap">
          ${linkedUid ? `<button type="button" class="btn btn-primary btn-sm" id="drawerOpenInboxCardBtn">${esc(t("board.open_card_btn", { card: entry.card }))}</button>` : ""}
          ${RUNTIME.writable && isPending ? `<button type="button" class="btn btn-sm" id="drawerAckOwnerInboxBtn">${esc(t("board.ack_directive_btn"))}</button>` : ""}
        </div>
      `,
    });
    const cardBtn = document.getElementById("drawerOpenInboxCardBtn");
    if (cardBtn && linkedUid) {
      cardBtn.addEventListener("click", () => openItemInspector(linkedUid));
    }
    const ackBtn = document.getElementById("drawerAckOwnerInboxBtn");
    if (ackBtn) {
      ackBtn.addEventListener("click", async () => {
        await executeControlAction("ack_inbox", { epic_id: entry.epic_id, entry_id: entry.id, by: getLocalHandle() });
        inspectorDialog.close();
      });
    }
  }

  function openBoardArchiveModal() {
    if (!RUNTIME.board_archive_api) {
      showToast(t("board.archive_writable_required"), "warn");
      return;
    }
    const b = SNAP.board || {};
    const msgCnt = b.total_messages != null ? b.total_messages : (b.messages || []).length;
    const compCnt = (b.recently_completed || []).length;
    openInspector({
      title: t("board.archive_modal_title"),
      badgesHtml: `<span class="pill pill-mono">${esc(t("board.archive_badge"))}</span><span class="pill">.eos-board/archive/</span>`,
      bodyHtml: `
        <p style="margin-top:0;font-size:13px;color:var(--text-secondary)">
          <strong>${esc(t("board.archive_nothing_deleted"))}</strong> ${esc(t("board.archive_modal_desc", { count: msgCnt }))}
        </p>
        <form id="boardArchiveForm" class="inline-form">
          <label style="font-size:12px;font-weight:600">${esc(t("board.archive_reason_label"))}
            <input name="reason" type="text" value="${esc(t("board.archive_reason_default"))}" required placeholder="${esc(t("board.archive_reason_placeholder"))}">
          </label>
          <label style="font-size:12px;font-weight:600">${esc(t("board.archive_epic_label"))} <span style="font-weight:400;color:var(--text-muted)">(${esc(t("board.archive_epic_hint"))})</span>
            <input name="epic" type="text" placeholder="e.g. EPIC_001_LAB">
          </label>
          <label style="display:flex;align-items:center;gap:8px;font-size:12.5px;cursor:pointer">
            <input name="clear_released" type="checkbox" checked>
            <span>${esc(t("board.archive_clear_released", { count: compCnt }))}</span>
          </label>
          <div style="display:flex;gap:8px;justify-content:flex-end;margin-top:6px">
            <button type="button" class="btn btn-sm" id="boardArchiveCancelBtn">${esc(t("common.cancel"))}</button>
            <button type="submit" class="btn btn-primary btn-sm">${esc(t("board.archive_confirm_btn"))}</button>
          </div>
        </form>
      `,
    });
    const cancelBtn = document.getElementById("boardArchiveCancelBtn");
    if (cancelBtn) cancelBtn.addEventListener("click", () => inspectorDialog.close());
    const form = document.getElementById("boardArchiveForm");
    if (form) {
      form.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        const fd = new FormData(form);
        try {
          const { res, data } = await apiPostJson(RUNTIME.board_archive_api, {
            confirm: true,
            reason: String(fd.get("reason") || t("board.archive_reason_default")).trim(),
            epic: String(fd.get("epic") || "").trim(),
            clear_released_presence: fd.get("clear_released") === "on",
            archived_by: getLocalHandle(),
          });
          if (!res.ok) {
            showToast(data.message || data.error || t("board.archive_failed"), "error");
            return;
          }
          if (data.board) {
            SNAP.board = data.board;
            rebuildSnapIndex(SNAP);
          }
          state.boardArchiveSelected = "";
          state.boardArchiveData = null;
          state.boardSearchHits = null;
          inspectorDialog.close();
          updateHeader();
          renderActiveTab();
          showToast(
            data.archive_id
              ? t("board.archive_success", { count: data.archived_messages, archive_id: data.archive_id })
              : t("board.archive_cleared_fresh"),
            "success"
          );
        } catch (err) {
          showToast(t("board.archive_unreachable"), "error");
        }
      });
    }
  }

  function normalizeHostname(host) {
    const s = String(host == null ? "" : host).trim().toLowerCase();
    if (!s || s === "—" || s === "-") return "";
    return s.replace(/\.local\.?$/i, "").replace(/\.$/, "");
  }

  function collectTeamMembers(b, ident) {
    const teamCfg = (b && b.team_config) || {};
    const devProf = (b && b.device_profile) || {};
    const usersMap = (b && b.users) || {};
    const teamMembers = Array.isArray(teamCfg.members) ? teamCfg.members : [];
    const presList = Array.isArray(b && b.presence) ? b.presence : [];
    const completedList = Array.isArray(b && b.recently_completed) ? b.recently_completed : [];
    const leaderHandle = String(teamCfg.leader || "").trim().toLowerCase();
    const safeIdent = ident && typeof ident === "object" ? ident : { handle: "owner", display_name: "Owner", role: "leader", uid: "owner" };

    const byHandle = new Map();
    const upsert = (rec) => {
      if (!rec || typeof rec !== "object") return;
      const h = String(rec.handle || rec.uid || "").trim();
      if (!h) return;
      const key = h.toLowerCase();
      const prev = byHandle.get(key) || {
        handle: h,
        display_name: h,
        role: "member",
        host: "—",
        last_seen: "—",
        uid: "",
        active_agents: [],
        online: false,
      };
      const incomingRole = String(rec.role || "").trim().toLowerCase();
      let effRole = incomingRole || prev.role || "member";
      if (leaderHandle && key === leaderHandle) effRole = "leader";
      byHandle.set(key, {
        handle: rec.handle || prev.handle,
        display_name: rec.display_name || prev.display_name,
        role: effRole,
        host: rec.host || prev.host,
        last_seen: rec.last_seen || prev.last_seen,
        uid: rec.uid || prev.uid || "",
        active_agents: prev.active_agents,
        online: prev.online || Boolean(rec.online),
      });
    };

    upsert({
      handle: safeIdent.handle || "owner",
      display_name: safeIdent.display_name || safeIdent.handle || "Owner",
      role: safeIdent.role || "leader",
      uid: safeIdent.uid || safeIdent.handle || "owner",
      host: devProf.hostname || "localhost",
      last_seen: "local",
      online: true,
    });
    teamMembers.forEach((m) => upsert(m));
    Object.values(usersMap).forEach((u) => {
      if (u && typeof u === "object") upsert(u);
    });
    presList.forEach((p) => {
      const h = String(p.user || "").trim();
      if (!h) return;
      const key = h.toLowerCase();
      if (!byHandle.has(key)) {
        upsert({ handle: h, display_name: h, role: key === leaderHandle ? "leader" : "member" });
      }
      const existing = byHandle.get(key);
      if (existing) {
        existing.host = p.host || existing.host;
        existing.last_seen = typeof p.age_seconds === "number" ? formatRelativeAge(p.age_seconds) : (p.last_seen || existing.last_seen);
        if (p.is_active !== false) {
          existing.online = true;
          if (p.agent && !existing.active_agents.includes(p.agent)) {
            existing.active_agents.push(p.agent);
          }
        }
      }
    });
    completedList.forEach((p) => {
      const h = String(p.user || "").trim();
      if (!h) return;
      const key = h.toLowerCase();
      const existing = byHandle.get(key);
      if (existing) {
        if (!existing.host || existing.host === "—") existing.host = p.host || existing.host;
        if (!existing.last_seen || existing.last_seen === "—") {
          existing.last_seen = typeof p.age_seconds === "number" ? formatRelativeAge(p.age_seconds) : (p.last_seen || existing.last_seen);
        }
      }
    });

    const isSoloMode = String(teamCfg.mode || "solo").trim().toLowerCase() !== "multi_user";
    let selfKey = String(safeIdent.handle || "owner").trim().toLowerCase();
    if (isSoloMode && teamMembers.length === 0 && byHandle.size > 1 && byHandle.has("owner")) {
      const ownerRec = byHandle.get("owner");
      const ownerNormHost = normalizeHostname((devProf && devProf.hostname) || (ownerRec && ownerRec.host));
      const hostsMatch = (candidateHost) => {
        const ch = normalizeHostname(candidateHost);
        if (!ownerNormHost || ownerNormHost === "localhost" || !ch || ch === "localhost") return true;
        return ch === ownerNormHost;
      };
      const mergeMemberInto = (target, src) => {
        if (!target || !src) return;
        (src.active_agents || []).forEach((ag) => {
          if (ag && !target.active_agents.includes(ag)) target.active_agents.push(ag);
        });
        target.online = Boolean(target.online || src.online);
        if ((!target.host || target.host === "—") && src.host && src.host !== "—") target.host = src.host;
        if ((!target.last_seen || target.last_seen === "—") && src.last_seen && src.last_seen !== "—") target.last_seen = src.last_seen;
        if (src.role === "leader") target.role = "leader";
      };
      if (selfKey !== "owner" && byHandle.has(selfKey)) {
        const selfRec = byHandle.get(selfKey);
        if (hostsMatch(ownerRec.host)) {
          mergeMemberInto(selfRec, ownerRec);
          byHandle.delete("owner");
        }
      } else if (selfKey === "owner") {
        const candidates = Array.from(byHandle.entries()).filter(
          ([k, rec]) => k !== "owner" && hostsMatch(rec.host)
        );
        if (candidates.length === 1) {
          const [targetKey, targetRec] = candidates[0];
          mergeMemberInto(targetRec, ownerRec);
          targetRec.role = "leader";
          byHandle.delete("owner");
          selfKey = targetKey;
        }
      }
    }

    return Array.from(byHandle.values())
      .map((m) => ({
        ...m,
        is_self: m.handle.toLowerCase() === selfKey,
      }))
      .sort((a, c) => {
        if (a.role === "leader" && c.role !== "leader") return -1;
        if (c.role === "leader" && a.role !== "leader") return 1;
        if (a.online !== c.online) return a.online ? -1 : 1;
        return a.handle.localeCompare(c.handle);
      });
  }

  function openGovernanceModal(lastInviteData) {
    const b = SNAP.board || {};
    const ident = getLocalIdentity();
    const teamCfg = b.team_config || {};
    const reclaimCfg = b.reclaim_config || {};
    const devProf = b.device_profile || {};
    const devDetected = b.device_profile_detected || devProf;
    const devOverridden = Boolean(b.device_profile_overridden);
    const trust = b.trust_summary || {};
    const usage24h = b.usage_24h || {};
    const teamMembers = Array.isArray(teamCfg.members) ? teamCfg.members : [];
    const invites = Array.isArray(b.invites) ? b.invites : [];
    const isLeader = ident.role === "leader" || !teamMembers.length;
    const msgPolicy = String(teamCfg.messaging_policy || "all_authorized").toLowerCase();
    const memberRows = collectTeamMembers(b, ident);

    const rolePill = ident.role === "leader"
      ? `<span class="pill pill-ready">★ ${esc(t("trust.role_leader"))}</span>`
      : `<span class="pill">${esc(ident.role || t("trust.role_member"))}</span>`;

    const trustCritList = Array.isArray(trust.critical_findings) ? trust.critical_findings : [];
    const trustWarnList = Array.isArray(trust.warnings) ? trust.warnings : [];
    const trustCritCount = Number(trust.critical_count || trustCritList.length || 0);
    const trustWarnCount = Number(trust.warning_count || trustWarnList.length || 0);
    const trustStatus = String(trust.status || "unknown").toLowerCase();
    let trustStatusPill = `<span class="pill pill-mono">${esc(t("trust.status_unknown"))}</span>`;
    if (trust.ok === false || trustStatus === "critical_failed" || trustCritCount > 0) {
      trustStatusPill = `<span class="pill pill-danger">🚨 ${esc(t("trust.status_alert", { count: trustCritCount }))}</span>`;
    } else if (trustStatus === "warnings" || trustWarnCount > 0) {
      trustStatusPill = `<span class="pill pill-held">⚠ ${esc(t("trust.status_warnings"))}</span>`;
    } else if (trustStatus === "verified") {
      trustStatusPill = `<span class="pill pill-ready">✓ ${esc(t("trust.status_verified"))}</span>`;
    } else if (trustStatus === "clean_unvendored") {
      trustStatusPill = `<span class="pill pill-mono">${esc(t("trust.status_clean_unvendored"))}</span>`;
    }

    const sandboxPill = trust.is_sandboxed
      ? `<span class="pill pill-ready">✓ ${esc(t("trust.sandbox_active"))}</span>`
      : trust.sandbox_required
      ? `<span class="pill pill-held">${esc(t("trust.sandbox_required"))}</span>`
      : `<span class="pill pill-mono">${esc(t("trust.sandbox_host_mode"))}</span>`;

    const trustOriginRaw = String(trust.origin_url || "").trim();
    const trustOriginSafe = trustOriginRaw ? safeUrl(trustOriginRaw, { trustTier: "unverified_peer" }) : "";
    const trustOriginHtml = trustOriginSafe
      ? `<a href="${esc(trustOriginSafe)}" target="_blank" rel="noopener noreferrer">${esc(trustOriginRaw)}</a>`
      : trustOriginRaw
      ? `<code>${esc(trustOriginRaw)}</code>`
      : `<span style="color:var(--text-muted)">${esc(t("trust.no_origin"))}</span>`;

    const trustOfficialRaw = String(trust.official_eos_url || "https://github.com/novaspivack/eos").trim();
    const trustOfficialSafe = safeUrl(trustOfficialRaw);
    const trustOfficialHtml = trustOfficialSafe
      ? `<a href="${esc(trustOfficialSafe)}" target="_blank" rel="noopener noreferrer">${esc(trustOfficialRaw)}</a>`
      : `<code>${esc(trustOfficialRaw)}</code>`;

    const inviteOriginUrl = String((lastInviteData && lastInviteData.origin_url) || trustOriginRaw || "").trim();
    const inviteOfficialUrl = String((lastInviteData && lastInviteData.official_eos_url) || trustOfficialRaw || "https://github.com/novaspivack/eos").trim();
    const inviteCliCmd = (lastInviteData && lastInviteData.cli_command) || `eos team join ${(lastInviteData && (lastInviteData.invite_uri || lastInviteData.token)) || ""}`;
    const inviteFallbackSnippet = lastInviteData
      ? [
          `You're invited to collaborate on ${SNAP.meta?.repo_id || "this EOS repo"}${inviteOriginUrl ? ` (${inviteOriginUrl})` : ""} as @${lastInviteData.handle || lastInviteData.github_username} (${lastInviteData.role || "member"}).`,
          `Expires in ${Math.round((Number(lastInviteData.ttl_seconds) || 600) / 60)} minute(s).`,
          ``,
          `Official EOS Source (ONLY install EOS from here): ${inviteOfficialUrl}`,
          `1. Verify repo before opening in an AI IDE: ~/.eos/bin/eos verify-repo --strict --repo <repo>`,
          `2. Consent & Resource Notice: Joining connects multi-user board streams and allows teammates to propose cards that—once approved—consume local compute and direct coding agents in this repo.`,
          `3. Sandbox Protection (ON by default for joiners): ~/.eos/bin/eos sandbox shell --repo <repo>`,
          ``,
          `Redeem invite:`,
          `  ${inviteCliCmd}`,
        ].join("\n")
      : "";
    const inviteEmailSnippet = lastInviteData
      ? String(lastInviteData.email_snippet || lastInviteData.security_notice || inviteFallbackSnippet)
      : "";

    const inviteResultHtml = lastInviteData
      ? `<div class="gov-invite-box">
          <strong>✓ ${esc(t("trust.invite_created", { handle: lastInviteData.handle || lastInviteData.github_username }))}</strong> — ${esc(t("trust.invite_expires_min", { minutes: Math.round((Number(lastInviteData.ttl_seconds) || 600) / 60) }))}
          <div style="margin-top:6px">
            <div style="font-size:11px;color:var(--text-muted)">${esc(t("trust.token_uri"))}:</div>
            <code style="word-break:break-all;font-size:11.5px">${esc(lastInviteData.invite_uri || lastInviteData.token)}</code>
          </div>
          <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:8px">
            <button type="button" class="btn btn-sm" data-copy-text="${esc(lastInviteData.invite_uri || lastInviteData.token)}">${esc(t("trust.copy_token_uri"))}</button>
            <button type="button" class="btn btn-sm" data-copy-text="${esc(inviteCliCmd)}">${esc(t("trust.copy_cli_join"))}</button>
            <button type="button" class="btn btn-sm" data-copy-text="${esc(inviteEmailSnippet)}">${esc(t("trust.copy_email_snippet"))}</button>
          </div>
        </div>`
      : "";

    const claims24 = Number(usage24h.claims_24h || 0);
    const tokens24 = Number(usage24h.tokens_24h || 0);
    const cost24Num = Number(usage24h.cost_usd_24h || 0);
    const cost24Str = Number.isFinite(cost24Num) ? cost24Num.toFixed(2) : "0.00";
    const usage24BadgeText = t("trust.usage_24h_badge", { claims: claims24, tokens: tokens24, cost: cost24Str });
    const formatCostCap = (val) => {
      if (val == null) return t("trust.unlimited");
      const n = Number(val);
      return Number.isFinite(n) ? `$${n.toFixed(2)}` : t("trust.unlimited");
    };

    const gpu = devProf.gpu || {};
    const detGpu = devDetected.gpu || {};
    const gpuTxt = gpu.available
      ? `${gpu.name || detGpu.name || "GPU"}${gpu.vram_gb ? ` (${gpu.vram_gb} GB)` : detGpu.vram_gb ? ` (${detGpu.vram_gb} GB)` : ""}`
      : detGpu.available
      ? t("trust.gpu_disabled_cap", { name: detGpu.name || "GPU" })
      : t("trust.none_detected");
    const detGpuTxt = detGpu.available
      ? `${detGpu.name || "GPU"}${detGpu.vram_gb ? ` (${detGpu.vram_gb} GB)` : ""}`
      : t("trust.none_detected");
    const dockerTxt = devProf.docker_available === true ? t("trust.available") : devProf.docker_available === false ? t("trust.unavailable") : t("trust.not_probed");
    const detDockerTxt = devDetected.docker_available === true ? t("trust.available") : devDetected.docker_available === false ? t("trust.unavailable") : t("trust.not_probed");
    const curMaxTier = String(devProf.max_tier || "unrestricted").toLowerCase();
    const maxTierOptions = [
      { value: "unrestricted", label: t("trust.tier_unrestricted") },
      { value: "light", label: t("trust.tier_light") },
      { value: "standard", label: t("trust.tier_standard") },
      { value: "heavy", label: t("trust.tier_heavy") },
      { value: "gpu", label: t("trust.tier_gpu") },
    ];

    const bodyHtml = `
      <div class="gov-section">
        <h3><span>${esc(t("trust.local_identity"))}</span>${rolePill}</h3>
        <form id="govIdentityForm" class="inline-form" style="margin-bottom:0;background:var(--bg-surface)">
          <div class="board-compose-row" style="grid-template-columns:repeat(2,minmax(0,1fr))">
            <label style="font-size:12px;font-weight:600">${esc(t("trust.col_handle"))}
              <input name="handle" type="text" required value="${esc(ident.handle)}" ${RUNTIME.writable ? "" : "disabled"}>
            </label>
            <label style="font-size:12px;font-weight:600">${esc(t("trust.col_display_name"))}
              <input name="display_name" type="text" value="${esc(ident.display_name)}" ${RUNTIME.writable ? "" : "disabled"}>
            </label>
          </div>
          <div id="govIdentityErr" class="gov-inline-err" hidden></div>
          <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap">
            <span style="font-size:11.5px;color:var(--text-muted)">UID: <code>${esc(ident.uid)}</code> · ${esc(t("trust.source_prefix"))} ${esc(ident.source)}</span>
            ${RUNTIME.writable && RUNTIME.board_identity_api ? `<button type="submit" class="btn btn-primary btn-sm">${esc(t("trust.save_handle"))}</button>` : ""}
          </div>
        </form>
      </div>

      <div class="gov-section">
        <h3><span>${esc(t("trust.team_roster", { count: memberRows.length }))}</span><span class="pill">${esc(teamCfg.mode || "solo")}</span></h3>
        <div class="board-table-wrap" style="margin-bottom:10px">
          <table class="data-table" style="min-width:520px">
            <thead>
              <tr><th>${esc(t("trust.col_handle"))}</th><th>${esc(t("trust.col_display_name"))}</th><th>${esc(t("trust.col_role"))}</th><th>${esc(t("trust.col_host"))}</th><th>${esc(t("trust.col_last_seen"))}</th>${isLeader && RUNTIME.writable ? `<th>${esc(t("trust.col_actions"))}</th>` : ""}</tr>
            </thead>
            <tbody>
              ${memberRows
                .map((m) => {
                  const isSelf = m.handle.toLowerCase() === ident.handle.toLowerCase();
                  const actionsCell = isLeader && RUNTIME.writable
                    ? `<td style="white-space:nowrap">
                        ${!isSelf && RUNTIME.board_governance_api && m.role !== "leader" ? `<button type="button" class="btn btn-sm" data-gov-transfer="${esc(m.handle)}">${esc(t("trust.make_leader"))}</button> ` : ""}
                        ${!isSelf && RUNTIME.board_kick_api ? `<button type="button" class="btn btn-danger btn-sm" data-gov-kick="${esc(m.handle)}">${esc(t("trust.kick"))}</button>` : (isSelf ? `<span style="color:var(--text-muted);font-size:11px">${esc(t("trust.you"))}</span>` : "")}
                      </td>`
                    : "";
                  return `<tr>
                    <td><code>@${esc(m.handle)}</code></td>
                    <td>${esc(m.display_name)}</td>
                    <td><span class="pill ${m.role === "leader" ? "pill-ready" : ""}">${m.role === "leader" ? `★ ${esc(t("trust.role_leader"))}` : esc(m.role)}</span></td>
                    <td><code>${esc(m.host)}</code></td>
                    <td>${esc(m.last_seen)}</td>
                    ${actionsCell}
                  </tr>`;
                })
                .join("")}
            </tbody>
          </table>
        </div>
        ${
          isLeader && RUNTIME.writable && RUNTIME.board_invite_api
            ? `<form id="govInviteForm" class="inline-form" style="margin-bottom:0;background:var(--bg-surface)">
                <strong style="font-size:12.5px">${esc(t("trust.invite_heading"))}</strong>
                <div class="board-compose-row">
                  <label style="font-size:11.5px;font-weight:600">${esc(t("trust.github_username"))}
                    <input name="github_username" type="text" required placeholder="e.g. octocat">
                  </label>
                  <label style="font-size:11.5px;font-weight:600">${esc(t("trust.handle_optional"))}
                    <input name="handle" type="text" placeholder="${esc(t("trust.handle_optional_placeholder"))}">
                  </label>
                  <label style="font-size:11.5px;font-weight:600">${esc(t("trust.col_role"))}
                    <select name="role">
                      <option value="member" selected>member</option>
                      <option value="reviewer">reviewer</option>
                      <option value="leader">leader</option>
                    </select>
                  </label>
                </div>
                <div style="display:flex;justify-content:flex-end">
                  <button type="submit" class="btn btn-primary btn-sm">${esc(t("trust.generate_invite_btn"))}</button>
                </div>
              </form>
              ${inviteResultHtml}`
            : ""
        }
        ${
          invites.length
            ? `<div style="margin-top:10px">
                <strong style="font-size:12px">${esc(t("trust.active_invites", { count: invites.length }))}</strong>
                <div class="list-stack" style="margin-top:6px">
                  ${invites
                    .map(
                      (inv) => `<div class="list-row" style="cursor:default">
                        <div>
                          <div class="list-row-title"><code>@${esc(inv.handle || inv.github_username)}</code> · <span class="pill">${esc(inv.role || "member")}</span> · <span class="pill">${esc(inv.status || "pending")}</span></div>
                          <div class="list-row-meta">ID: ${esc(inv.invite_id)} · ${typeof inv.remaining_seconds === "number" ? formatRemainingTtl(inv.remaining_seconds) : esc(inv.expires_at || "")}</div>
                        </div>
                        ${
                          isLeader && RUNTIME.writable && RUNTIME.board_invite_api && inv.status === "join_requested"
                            ? `<button type="button" class="btn btn-ok btn-sm" data-gov-accept-invite="${esc(inv.invite_id)}">${esc(t("trust.accept_join"))}</button>`
                            : ""
                        }
                      </div>`
                    )
                    .join("")}
                </div>
              </div>`
            : ""
        }
      </div>

      <form id="govPolicyForm" class="gov-section">
        <h3><span>${esc(t("trust.policy_heading"))}</span><span class="pill">eos_repo_config.yaml</span></h3>
        <div class="gov-policy-grid">
          <label class="gov-policy-card">
            <input type="radio" name="messaging_policy" value="all_authorized" ${msgPolicy === "all_authorized" ? "checked" : ""} ${isLeader && RUNTIME.writable ? "" : "disabled"}>
            <div>
              <strong>${esc(t("trust.policy_all_authorized"))}</strong>
              <div style="font-size:11.5px;color:var(--text-secondary)">${esc(t("trust.policy_all_authorized_desc"))}</div>
            </div>
          </label>
          <label class="gov-policy-card">
            <input type="radio" name="messaging_policy" value="moderated" ${msgPolicy === "moderated" ? "checked" : ""} ${isLeader && RUNTIME.writable ? "" : "disabled"}>
            <div>
              <strong>${esc(t("trust.policy_moderated"))}</strong>
              <div style="font-size:11.5px;color:var(--text-secondary)">${esc(t("trust.policy_moderated_desc"))}</div>
            </div>
          </label>
          <label class="gov-policy-card">
            <input type="radio" name="messaging_policy" value="leader_only" ${msgPolicy === "leader_only" ? "checked" : ""} ${isLeader && RUNTIME.writable ? "" : "disabled"}>
            <div>
              <strong>${esc(t("trust.policy_leader_only"))}</strong>
              <div style="font-size:11.5px;color:var(--text-secondary)">${esc(t("trust.policy_leader_only_desc"))}</div>
            </div>
          </label>
        </div>

        <label class="checkbox-label" style="font-weight:600;margin-bottom:6px">
          <input type="checkbox" name="auto_reclaim_enabled" ${reclaimCfg.auto_reclaim_enabled !== false ? "checked" : ""} ${isLeader && RUNTIME.writable ? "" : "disabled"}>
          <span>${esc(t("trust.enable_auto_reclaim"))}</span>
        </label>
        <div class="gov-reclaim-grid">
          <label>${esc(t("trust.blocking_timeout_min"))}
            <input type="number" min="1" name="blocking_timeout_minutes" value="${esc(reclaimCfg.blocking_timeout_minutes ?? 30)}" ${isLeader && RUNTIME.writable ? "" : "disabled"}>
          </label>
          <label>${esc(t("trust.idle_timeout_min"))}
            <input type="number" min="1" name="idle_timeout_minutes" value="${esc(reclaimCfg.idle_timeout_minutes ?? 60)}" ${isLeader && RUNTIME.writable ? "" : "disabled"}>
          </label>
          <label>${esc(t("trust.max_blocking_claim_min"))}
            <input type="number" min="1" name="max_blocking_claim_minutes" value="${reclaimCfg.max_blocking_claim_minutes != null ? esc(reclaimCfg.max_blocking_claim_minutes) : ""}" placeholder="${esc(t("common.none_lower"))}" ${isLeader && RUNTIME.writable ? "" : "disabled"}>
          </label>
          <label>${esc(t("trust.local_stall_min"))}
            <input type="number" min="1" name="local_stall_minutes" value="${esc(reclaimCfg.local_stall_minutes ?? 20)}" ${isLeader && RUNTIME.writable ? "" : "disabled"}>
          </label>
          <label>${esc(t("trust.local_dirty_action"))}
            <select name="local_dirty_action" ${isLeader && RUNTIME.writable ? "" : "disabled"}>
              <option value="block" ${(reclaimCfg.local_dirty_action || "block") === "block" ? "selected" : ""}>${esc(t("trust.dirty_block"))}</option>
              <option value="todo" ${reclaimCfg.local_dirty_action === "todo" ? "selected" : ""}>${esc(t("trust.dirty_todo"))}</option>
            </select>
          </label>
        </div>
        ${
          isLeader && RUNTIME.writable && RUNTIME.board_governance_api
            ? `<div style="display:flex;justify-content:flex-end;margin-top:10px">
                <button type="submit" class="btn btn-primary btn-sm">${esc(t("trust.save_policy_btn"))}</button>
              </div>`
            : ""
        }
      </form>

      <div class="gov-section">
        <h3>
          <span>${t("trust.supply_chain_heading") === "Supply-Chain, Trust & Joiner Sandbox" ? "Supply-Chain, Trust &amp; Joiner Sandbox" : esc(t("trust.supply_chain_heading"))}</span>
          <span style="display:flex;gap:6px;flex-wrap:wrap">${trustStatusPill}${sandboxPill}</span>
        </h3>
        <div class="gov-trust-meta">
          <div class="gov-trust-row">
            <div class="meta-cell-label">${esc(t("trust.repo_origin"))}</div>
            <div>${trustOriginHtml}</div>
          </div>
          <div class="gov-trust-row">
            <div class="meta-cell-label">${esc(t("trust.official_eos_source"))}</div>
            <div>${trustOfficialHtml}</div>
          </div>
        </div>
        ${
          trustCritList.length
            ? `<div class="gov-trust-findings is-critical">
                <strong style="color:var(--danger)">${esc(t("trust.critical_findings_heading", { count: trustCritCount }))}</strong>
                <ul>${trustCritList.map((item) => `<li>${esc(item)}</li>`).join("")}</ul>
                ${renderManifestSkewHintHtml(trustCritList)}
              </div>`
            : ""
        }
        ${
          trustWarnList.length
            ? `<div class="gov-trust-findings is-warning">
                <strong style="color:var(--warn)">${esc(t("trust.warnings_heading", { count: trustWarnCount }))}</strong>
                <ul>${trustWarnList.map((item) => `<li>${esc(item)}</li>`).join("")}</ul>
              </div>`
            : ""
        }
        ${
          !trustCritList.length && !trustWarnList.length
            ? `<div class="gov-device-help" style="margin-top:0">
                ✓ ${esc(t("trust.no_critical_findings"))} <code>eos verify-repo --strict</code>.
              </div>`
            : ""
        }
        ${
          trust.sandbox_required && !trust.is_sandboxed
            ? `<div class="gov-device-help">
                <strong>${esc(t("trust.joiner_sandbox_required"))}</strong> <code>eos sandbox shell</code> / <code>.eos-local/devcontainer</code> / <code>eos trust allow-unsandboxed --ack-host-risk</code>.
              </div>`
            : ""
        }
      </div>

      <div class="gov-section" style="margin-bottom:0">
        <h3>
          <span>${esc(t("trust.device_capacity_heading"))} ${RUNTIME.writable && RUNTIME.board_device_api ? esc(t("trust.device_offered_suffix")) : esc(t("trust.readonly_suffix"))}</span>
          <span class="pill ${devOverridden ? "pill-held" : "pill-mono"}">${devOverridden ? esc(t("trust.custom_cap_badge", { tier: curMaxTier })) : esc(t("trust.auto_detected_badge", { tier: curMaxTier }))}</span>
        </h3>
        <div class="gov-device-detected">
          <strong>${esc(t("trust.auto_detected_hw"))}</strong>
          ${esc(t("trust.cpu_cores_count", { count: devDetected.cpu_cores ?? "—" }))} ·
          ${devDetected.ram_gb != null ? `${esc(devDetected.ram_gb)} GB RAM` : "RAM —"} ·
          ${devDetected.disk_free_gb != null ? esc(t("trust.disk_free_gb", { gb: devDetected.disk_free_gb })) : esc(t("trust.disk_dash"))} ·
          GPU: ${esc(detGpuTxt)} ·
          Docker: ${esc(detDockerTxt)}
        </div>
        ${
          RUNTIME.writable && RUNTIME.board_device_api
            ? `<form id="govDeviceForm" class="inline-form" style="margin-bottom:0;background:var(--bg-surface)">
                <div class="gov-reclaim-grid" style="margin-top:0">
                  <label>${esc(t("trust.offered_cpu"))}
                    <input type="number" min="1" step="1" name="cpu_cores" value="${esc(devProf.cpu_cores ?? "")}" placeholder="${esc(devDetected.cpu_cores ?? "auto")}">
                  </label>
                  <label>${esc(t("trust.offered_ram"))}
                    <input type="number" min="0.5" step="0.5" name="ram_gb" value="${devProf.ram_gb != null ? esc(devProf.ram_gb) : ""}" placeholder="${devDetected.ram_gb != null ? esc(devDetected.ram_gb) : "auto"}">
                  </label>
                  <label>${esc(t("trust.offered_disk"))}
                    <input type="number" min="0" step="1" name="disk_free_gb" value="${devProf.disk_free_gb != null ? esc(devProf.disk_free_gb) : ""}" placeholder="${devDetected.disk_free_gb != null ? esc(devDetected.disk_free_gb) : "auto"}">
                  </label>
                  <label style="grid-column:span 2">${esc(t("trust.max_workload_tier"))}
                    <select name="max_tier">
                      ${maxTierOptions
                        .map((o) => `<option value="${esc(o.value)}" ${curMaxTier === o.value ? "selected" : ""}>${esc(o.label)}</option>`)
                        .join("")}
                    </select>
                  </label>
                </div>
                <div class="gov-device-checks">
                  <label class="checkbox-label">
                    <input type="checkbox" name="allow_gpu" ${gpu.available ? "checked" : ""}>
                    <span>${esc(t("trust.allow_gpu"))} (${esc(gpuTxt)})</span>
                  </label>
                  <label class="checkbox-label">
                    <input type="checkbox" name="allow_docker" ${devProf.docker_available !== false ? "checked" : ""}>
                    <span>${esc(t("trust.allow_docker"))} (${esc(dockerTxt)})</span>
                  </label>
                </div>
                <div class="gov-quota-box">
                  <div class="gov-quota-header">
                    <strong>${esc(t("trust.quotas_heading"))}</strong>
                    <span class="pill pill-mono">${esc(usage24BadgeText)}</span>
                  </div>
                  <div class="gov-reclaim-grid">
                    <label>${esc(t("trust.max_concurrent_agents"))}
                      <input type="number" min="1" step="1" name="max_concurrent_agents" value="${devProf.max_concurrent_agents != null ? esc(devProf.max_concurrent_agents) : ""}" placeholder="${esc(t("trust.unlimited"))}">
                    </label>
                    <label>${esc(t("trust.max_subagents_card"))}
                      <input type="number" min="1" step="1" name="max_subagents_per_card" value="${devProf.max_subagents_per_card != null ? esc(devProf.max_subagents_per_card) : ""}" placeholder="${esc(t("trust.unlimited"))}">
                    </label>
                    <label>${esc(t("trust.max_cards_24h"))}
                      <input type="number" min="1" step="1" name="max_cards_per_day" value="${devProf.max_cards_per_day != null ? esc(devProf.max_cards_per_day) : ""}" placeholder="${esc(t("trust.unlimited"))}">
                    </label>
                    <label>${esc(t("trust.max_daily_tokens"))}
                      <input type="number" min="1" step="1" name="max_daily_tokens" value="${devProf.max_daily_tokens != null ? esc(devProf.max_daily_tokens) : ""}" placeholder="${esc(t("trust.unlimited"))}">
                    </label>
                    <label>${esc(t("trust.max_daily_cost"))}
                      <input type="number" min="0.01" step="any" name="max_daily_cost_usd" value="${devProf.max_daily_cost_usd != null ? esc(devProf.max_daily_cost_usd) : ""}" placeholder="${esc(t("trust.unlimited"))}">
                    </label>
                    <label>${esc(t("trust.max_tokens_card"))}
                      <input type="number" min="1" step="1" name="max_tokens_per_card" value="${devProf.max_tokens_per_card != null ? esc(devProf.max_tokens_per_card) : ""}" placeholder="${esc(t("trust.unlimited"))}">
                    </label>
                    <label>${esc(t("trust.max_cost_card"))}
                      <input type="number" min="0.01" step="any" name="max_cost_usd_per_card" value="${devProf.max_cost_usd_per_card != null ? esc(devProf.max_cost_usd_per_card) : ""}" placeholder="${esc(t("trust.unlimited"))}">
                    </label>
                    <label>${esc(t("trust.max_wall_card"))}
                      <input type="number" min="1" step="any" name="max_wall_minutes_per_card" value="${devProf.max_wall_minutes_per_card != null ? esc(devProf.max_wall_minutes_per_card) : ""}" placeholder="${esc(t("trust.unlimited"))}">
                    </label>
                  </div>
                </div>
                <div id="govDeviceErr" class="gov-inline-err" hidden></div>
                <div class="gov-device-help">
                  ${esc(t("trust.device_help_editable"))} <code>~/.eos/device_profile.json</code> · <code>.eos-local/device_profile.json</code>
                </div>
                <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;margin-top:8px">
                  <button type="button" id="govDeviceResetBtn" class="btn btn-sm" ${devOverridden ? "" : "disabled"}>${esc(t("trust.reset_auto_detected"))}</button>
                  <button type="submit" class="btn btn-primary btn-sm">${esc(t("trust.save_device_limits"))}</button>
                </div>
              </form>`
            : `<div class="gov-quota-header" style="margin-bottom:8px">
                <strong>${esc(t("trust.hw_quotas_heading"))}</strong>
                <span class="pill pill-mono">${esc(usage24BadgeText)}</span>
              </div>
              <div class="gov-device-grid">
                <div class="gov-device-stat"><div class="meta-cell-label">${esc(t("trust.col_cpu_cores"))}</div><strong>${esc(devProf.cpu_cores ?? "—")}</strong></div>
                <div class="gov-device-stat"><div class="meta-cell-label">RAM</div><strong>${devProf.ram_gb != null ? `${esc(devProf.ram_gb)} GB` : "—"}</strong></div>
                <div class="gov-device-stat"><div class="meta-cell-label">${esc(t("trust.col_disk_free"))}</div><strong>${devProf.disk_free_gb != null ? `${esc(devProf.disk_free_gb)} GB` : "—"}</strong></div>
                <div class="gov-device-stat"><div class="meta-cell-label">GPU</div><strong>${esc(gpuTxt)}</strong></div>
                <div class="gov-device-stat"><div class="meta-cell-label">Docker</div><strong>${esc(dockerTxt)}</strong></div>
                <div class="gov-device-stat"><div class="meta-cell-label">${esc(t("trust.col_max_tier"))}</div><strong>${esc(curMaxTier)}</strong></div>
                <div class="gov-device-stat"><div class="meta-cell-label">${esc(t("trust.max_concurrent_agents"))}</div><strong>${devProf.max_concurrent_agents != null ? esc(devProf.max_concurrent_agents) : esc(t("trust.unlimited"))}</strong></div>
                <div class="gov-device-stat"><div class="meta-cell-label">${esc(t("trust.max_subagents_card"))}</div><strong>${devProf.max_subagents_per_card != null ? esc(devProf.max_subagents_per_card) : esc(t("trust.unlimited"))}</strong></div>
                <div class="gov-device-stat"><div class="meta-cell-label">${esc(t("trust.max_cards_24h"))}</div><strong>${devProf.max_cards_per_day != null ? esc(devProf.max_cards_per_day) : esc(t("trust.unlimited"))}</strong></div>
                <div class="gov-device-stat"><div class="meta-cell-label">${esc(t("trust.max_daily_tokens"))}</div><strong>${devProf.max_daily_tokens != null ? esc(devProf.max_daily_tokens) : esc(t("trust.unlimited"))}</strong></div>
                <div class="gov-device-stat"><div class="meta-cell-label">${esc(t("trust.max_daily_cost"))}</div><strong>${esc(formatCostCap(devProf.max_daily_cost_usd))}</strong></div>
                <div class="gov-device-stat"><div class="meta-cell-label">${esc(t("trust.max_tokens_card"))}</div><strong>${devProf.max_tokens_per_card != null ? esc(devProf.max_tokens_per_card) : esc(t("trust.unlimited"))}</strong></div>
                <div class="gov-device-stat"><div class="meta-cell-label">${esc(t("trust.max_cost_card"))}</div><strong>${esc(formatCostCap(devProf.max_cost_usd_per_card))}</strong></div>
                <div class="gov-device-stat"><div class="meta-cell-label">${esc(t("trust.max_wall_card"))}</div><strong>${devProf.max_wall_minutes_per_card != null ? `${esc(devProf.max_wall_minutes_per_card)}m` : esc(t("trust.unlimited"))}</strong></div>
              </div>
              <div class="gov-device-help">
                ${esc(t("trust.device_help_ro"))} <code>--writable</code> · <code>.eos-local/device_profile.json</code>.
              </div>`
        }
      </div>
    `;

    openInspector({
      title: t("trust.modal_title"),
      badgesHtml: `<span class="pill pill-mono">@${esc(ident.handle)}</span>${rolePill}`,
      bodyHtml,
    });

    const idForm = document.getElementById("govIdentityForm");
    if (idForm && RUNTIME.writable && RUNTIME.board_identity_api) {
      idForm.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        const fd = new FormData(idForm);
        const errBox = document.getElementById("govIdentityErr");
        if (errBox) errBox.hidden = true;
        try {
          const { res, data } = await apiPostJson(RUNTIME.board_identity_api, {
            handle: String(fd.get("handle") || "").trim(),
            display_name: String(fd.get("display_name") || "").trim(),
            uid: ident.uid,
          });
          if (!res.ok) {
            const msg = data.message || data.error || t("trust.handle_update_failed");
            if (errBox) {
              errBox.textContent = res.status === 409 ? `${t("trust.handle_conflict")}: ${msg}` : msg;
              errBox.hidden = false;
            }
            showToast(msg, "error");
            return;
          }
          if (data.board) SNAP.board = data.board;
          else if (data.local_identity && SNAP.board) SNAP.board.local_identity = data.local_identity;
          rebuildSnapIndex(SNAP);
          updateHeader();
          updateGlobalTrustAlertBanner();
          if (state.tab === "board") renderBoard();
          openGovernanceModal();
          showToast(t("trust.identity_updated", { handle: (data.local_identity || {}).handle || fd.get("handle") }), "ok");
        } catch (err) {
          showToast(t("trust.identity_unreachable"), "error");
        }
      });
    }

    const invForm = document.getElementById("govInviteForm");
    if (invForm && RUNTIME.writable && RUNTIME.board_invite_api) {
      invForm.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        const fd = new FormData(invForm);
        try {
          const { res, data } = await apiPostJson(RUNTIME.board_invite_api, {
            github_username: String(fd.get("github_username") || "").trim(),
            handle: String(fd.get("handle") || "").trim(),
            role: String(fd.get("role") || "member").trim(),
            by: getLocalHandle(),
          });
          if (!res.ok) {
            showToast(data.message || data.error || t("trust.invite_failed"), "error");
            return;
          }
          if (data.board) {
            SNAP.board = data.board;
            rebuildSnapIndex(SNAP);
          }
          openGovernanceModal(data.invite || null);
          showToast(t("trust.invite_created_toast"), "ok");
        } catch (err) {
          showToast(t("trust.invite_unreachable"), "error");
        }
      });
    }

    const polForm = document.getElementById("govPolicyForm");
    if (polForm && isLeader && RUNTIME.writable && RUNTIME.board_governance_api) {
      polForm.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        const fd = new FormData(polForm);
        const maxBlockRaw = String(fd.get("max_blocking_claim_minutes") || "").trim();
        const reclaimPolicy = {
          auto_reclaim_enabled: fd.get("auto_reclaim_enabled") === "on",
          blocking_timeout_minutes: parseInt(String(fd.get("blocking_timeout_minutes") || "30"), 10),
          idle_timeout_minutes: parseInt(String(fd.get("idle_timeout_minutes") || "60"), 10),
          max_blocking_claim_minutes: maxBlockRaw === "" ? null : parseInt(maxBlockRaw, 10),
          local_stall_minutes: parseInt(String(fd.get("local_stall_minutes") || "20"), 10),
          local_dirty_action: String(fd.get("local_dirty_action") || "block"),
        };
        try {
          const { res, data } = await apiPostJson(RUNTIME.board_governance_api, {
            messaging_policy: String(fd.get("messaging_policy") || "all_authorized"),
            reclaim_policy: reclaimPolicy,
            by: getLocalHandle(),
          });
          if (!res.ok) {
            showToast(data.message || data.error || t("trust.policy_save_failed"), "error");
            return;
          }
          if (data.board) {
            SNAP.board = data.board;
            rebuildSnapIndex(SNAP);
          }
          updateGlobalTrustAlertBanner();
          if (state.tab === "board") renderBoard();
          openGovernanceModal();
          showToast(t("trust.policy_saved"), "ok");
        } catch (err) {
          showToast(t("trust.governance_unreachable"), "error");
        }
      });
    }

    const devForm = document.getElementById("govDeviceForm");
    if (devForm && RUNTIME.writable && RUNTIME.board_device_api) {
      devForm.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        const fd = new FormData(devForm);
        const errBox = document.getElementById("govDeviceErr");
        if (errBox) errBox.hidden = true;
        const payload = {
          max_tier: String(fd.get("max_tier") || "unrestricted").trim(),
          allow_gpu: fd.get("allow_gpu") === "on",
          allow_docker: fd.get("allow_docker") === "on",
        };
        const cpuRaw = String(fd.get("cpu_cores") || "").trim();
        if (cpuRaw !== "") payload.cpu_cores = Number(cpuRaw);
        const ramRaw = String(fd.get("ram_gb") || "").trim();
        if (ramRaw !== "") payload.ram_gb = Number(ramRaw);
        const diskRaw = String(fd.get("disk_free_gb") || "").trim();
        if (diskRaw !== "") payload.disk_free_gb = Number(diskRaw);
        [
          "max_concurrent_agents",
          "max_subagents_per_card",
          "max_cards_per_day",
          "max_daily_tokens",
          "max_tokens_per_card",
        ].forEach((field) => {
          const raw = String(fd.get(field) || "").trim();
          payload[field] = raw === "" ? null : Number(raw);
        });
        [
          "max_daily_cost_usd",
          "max_cost_usd_per_card",
          "max_wall_minutes_per_card",
        ].forEach((field) => {
          const raw = String(fd.get(field) || "").trim();
          payload[field] = raw === "" ? null : Number(raw);
        });
        try {
          const { res, data } = await apiPostJson(RUNTIME.board_device_api, payload);
          if (!res.ok) {
            const msg = data.message || data.error || t("trust.device_save_failed");
            if (errBox) {
              errBox.textContent = msg;
              errBox.hidden = false;
            }
            showToast(msg, "error");
            return;
          }
          if (data.board) SNAP.board = data.board;
          rebuildSnapIndex(SNAP);
          openGovernanceModal();
          showToast(t("trust.device_saved"), "ok");
        } catch (err) {
          showToast(t("trust.device_unreachable"), "error");
        }
      });

      const resetBtn = document.getElementById("govDeviceResetBtn");
      if (resetBtn) {
        resetBtn.addEventListener("click", async () => {
          try {
            const { res, data } = await apiPostJson(RUNTIME.board_device_api, { reset: true });
            if (!res.ok) {
              showToast(data.message || data.error || t("trust.device_reset_failed"), "error");
              return;
            }
            if (data.board) SNAP.board = data.board;
            rebuildSnapIndex(SNAP);
            openGovernanceModal();
            showToast(t("trust.device_reset_ok"), "ok");
          } catch (err) {
            showToast(t("trust.device_unreachable"), "error");
          }
        });
      }
    }

    inspectorBody.querySelectorAll("[data-gov-kick]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const target = btn.dataset.govKick;
        if (!target || !window.confirm(t("trust.confirm_kick", { handle: target }))) return;
        try {
          const { res, data } = await apiPostJson(RUNTIME.board_kick_api, {
            handle: target,
            by: getLocalHandle(),
            reason: `Revoked by @${getLocalHandle()}`,
          });
          if (!res.ok) {
            showToast(data.message || data.error || t("trust.kick_failed"), "error");
            return;
          }
          if (data.snapshot) SNAP = data.snapshot;
          else if (data.board) SNAP.board = data.board;
          rebuildSnapIndex(SNAP);
          updateHeader();
          renderActiveTab();
          openGovernanceModal();
          const recCnt = Array.isArray(data.reclaimed_cards) ? data.reclaimed_cards.length : 0;
          showToast(recCnt ? t("trust.revoked_reclaimed", { handle: target, count: recCnt }) : t("trust.revoked_handle", { handle: target }), "warn");
        } catch (err) {
          showToast(t("trust.kick_unreachable"), "error");
        }
      });
    });

    inspectorBody.querySelectorAll("[data-gov-transfer]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const target = btn.dataset.govTransfer;
        if (!target || !window.confirm(t("trust.confirm_transfer", { handle: target }))) return;
        try {
          const { res, data } = await apiPostJson(RUNTIME.board_governance_api, {
            transfer_leader_to: target,
            by: getLocalHandle(),
          });
          if (!res.ok) {
            showToast(data.message || data.error || t("trust.transfer_failed"), "error");
            return;
          }
          if (data.board) SNAP.board = data.board;
          rebuildSnapIndex(SNAP);
          updateHeader();
          updateGlobalTrustAlertBanner();
          if (state.tab === "board") renderBoard();
          openGovernanceModal();
          showToast(t("trust.transferred_leadership", { handle: target }), "ok");
        } catch (err) {
          showToast(t("trust.governance_unreachable"), "error");
        }
      });
    });

    inspectorBody.querySelectorAll("[data-gov-accept-invite]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const invId = btn.dataset.govAcceptInvite;
        if (!invId) return;
        try {
          const { res, data } = await apiPostJson(RUNTIME.board_invite_api, {
            action: "accept_join",
            invite_id: invId,
            by: getLocalHandle(),
          });
          if (!res.ok) {
            showToast(data.message || data.error || t("trust.accept_join_failed"), "error");
            return;
          }
          if (data.board) SNAP.board = data.board;
          rebuildSnapIndex(SNAP);
          openGovernanceModal();
          showToast(t("trust.accepted_invite", { id: invId }), "ok");
        } catch (err) {
          showToast(t("trust.invite_unreachable"), "error");
        }
      });
    });
  }

  async function fetchBoardApplications(showToastOnDone) {
    if (!RUNTIME.applications_api || state.boardApplicationsLoading) return;
    state.boardApplicationsLoading = true;
    state.boardApplicationsError = "";
    try {
      const res = await fetch(RUNTIME.applications_api, { cache: "no-store" });
      const data = await res.json();
      if (!res.ok) {
        state.boardApplicationsError = (data && (data.message || data.error)) || `HTTP ${res.status}`;
      } else {
        state.boardApplicationsData = data;
      }
      if (showToastOnDone) showToast(t("board.apps_refreshed"), "ok");
    } catch (err) {
      state.boardApplicationsError = t("board.apps_load_failed");
    } finally {
      state.boardApplicationsLoading = false;
      if (state.tab === "board") renderBoard();
    }
  }

  function openApplicationInspector(app) {
    if (!app) return;
    const st = String(app.status || "pending").toLowerCase();
    const warns = Array.isArray(app.suspicious_warnings) ? app.suspicious_warnings : [];
    const badges = [
      `<span class="pill pill-mono">${esc(app.application_id || "")}</span>`,
      `<span class="pill ${st === "pending" ? "pill-held" : st === "accepted" ? "pill-ready" : "pill-danger"}">${esc(statusLabel(st))}</span>`,
      `<span class="pill pill-mono">${esc(app.role_requested || "contributor")}</span>`,
      app.ssh_pop_verified ? `<span class="pill pill-ready">${esc(t("board.app_ssh_verified"))}</span>` : `<span class="pill pill-held">${esc(t("board.app_ssh_unverified"))}</span>`,
    ];
    const isPending = st === "pending";
    const actionFormHtml = isPending && RUNTIME.writable && RUNTIME.applications_api
      ? `<form id="appReviewForm" class="inline-form" style="margin-top:14px">
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px">
            <label>
              <div class="meta-cell-label" style="margin-bottom:4px">${esc(t("board.app_assigned_role"))}</div>
              <select name="role">
                <option value="contributor" ${(app.role_requested || "contributor") === "contributor" ? "selected" : ""}>contributor</option>
                <option value="member" ${app.role_requested === "member" ? "selected" : ""}>member</option>
                <option value="observer" ${app.role_requested === "observer" ? "selected" : ""}>observer</option>
              </select>
            </label>
            <label>
              <div class="meta-cell-label" style="margin-bottom:4px">${esc(t("board.app_reason_label"))}</div>
              <input name="message" type="text" placeholder="${esc(t("board.app_reason_placeholder"))}">
            </label>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button type="button" class="btn btn-ok btn-sm" id="appAcceptBtn">✓ ${esc(t("board.app_accept_btn"))}</button>
            <button type="button" class="btn btn-danger btn-sm" id="appDeclineBtn">✕ ${esc(t("board.app_decline_btn"))}</button>
          </div>
        </form>`
      : "";

    openInspector({
      title: `${t("board.app_inspector_title")} · @${app.github_handle || "applicant"}`,
      badgesHtml: badges.join(""),
      bodyHtml: `
        <div class="board-trust-alert-banner" style="margin-bottom:12px" role="note">
          <div>
            <strong>${esc(t("board.app_untrusted_fence_title"))}</strong>
            <div style="font-size:12px;margin-top:2px">${esc(t("board.app_untrusted_fence_desc"))}</div>
          </div>
        </div>
        ${warns.length ? `<div class="panel" style="border-color:var(--danger);margin-bottom:12px"><strong style="color:var(--danger)">${esc(t("board.app_suspicious_warnings"))}</strong><ul>${warns.map((w) => `<li>${esc(w)}</li>`).join("")}</ul></div>` : ""}
        <div class="meta-grid">
          <div class="meta-cell"><div class="meta-cell-label">${esc(t("board.app_col_github"))}</div><div class="meta-cell-val"><code>@${esc(app.github_handle || "")}</code></div></div>
          <div class="meta-cell"><div class="meta-cell-label">${esc(t("board.app_col_submitted"))}</div><div class="meta-cell-val">${esc(app.submitted_at || "—")}</div></div>
          <div class="meta-cell"><div class="meta-cell-label">${esc(t("board.app_col_ssh"))}</div><div class="meta-cell-val"><code>${esc(app.ssh_key_fingerprint || "—")}</code></div></div>
          <div class="meta-cell"><div class="meta-cell-label">${esc(t("board.meta_source"))}</div><div class="meta-cell-val">${esc(app.source || "cli")} ${app.source_ref ? `(${esc(app.source_ref)})` : ""}</div></div>
          <div class="meta-cell meta-cell-full"><div class="meta-cell-label">${esc(t("board.app_col_hardware"))}</div><div class="meta-cell-val">${esc(app.hardware || "—")}</div></div>
          <div class="meta-cell meta-cell-full"><div class="meta-cell-label">${esc(t("board.app_col_experience"))}</div><div class="meta-cell-val">${esc(app.experience || "—")}</div></div>
        </div>
        <div class="section-heading" style="margin-top:12px">${esc(t("board.app_statement"))}</div>
        <div class="msg-reader-box">${esc(app.statement || t("board.app_no_statement"))}</div>
        ${actionFormHtml}
      `,
    });

    const renderAcceptedInviteResult = (resObj) => {
      const invObj = (resObj && resObj.invite) || {};
      const inviteUri = String(invObj.invite_uri || invObj.token || "");
      const replyMd = String((resObj && (resObj.reply_markdown || resObj.welcome_message)) || invObj.email_snippet || "");
      const ttlMin = Math.max(1, Math.round((Number(invObj.ttl_seconds) || 600) / 60));

      while (inspectorBody.firstChild) {
        inspectorBody.removeChild(inspectorBody.firstChild);
      }

      const box = document.createElement("div");
      box.className = "gov-invite-box";
      box.id = "appAcceptedResultBox";

      const titleEl = document.createElement("strong");
      titleEl.textContent = `✓ ${t("board.app_accepted_minted", { handle: app.github_handle || "applicant", minutes: ttlMin })}`;
      box.appendChild(titleEl);

      const warnEl = document.createElement("div");
      warnEl.style.fontSize = "12px";
      warnEl.style.marginTop = "4px";
      warnEl.textContent = t("board.app_copy_now_warn");
      box.appendChild(warnEl);

      const uriWrap = document.createElement("div");
      uriWrap.style.marginTop = "10px";
      const uriLabel = document.createElement("div");
      uriLabel.className = "meta-cell-label";
      uriLabel.textContent = t("board.app_single_use_uri");
      uriWrap.appendChild(uriLabel);

      const uriInput = document.createElement("input");
      uriInput.type = "text";
      uriInput.id = "appAcceptedInviteUri";
      uriInput.readOnly = true;
      uriInput.value = inviteUri;
      uriInput.textContent = inviteUri;
      uriInput.setAttribute("readonly", "readonly");
      uriInput.style.width = "100%";
      uriInput.style.fontFamily = "var(--font-mono, monospace)";
      uriInput.style.fontSize = "12px";
      uriInput.style.marginTop = "4px";
      uriWrap.appendChild(uriInput);

      const uriCopyBtn = document.createElement("button");
      uriCopyBtn.type = "button";
      uriCopyBtn.id = "appCopyInviteUriBtn";
      uriCopyBtn.className = "btn btn-sm";
      uriCopyBtn.style.marginTop = "6px";
      uriCopyBtn.dataset.copyText = inviteUri;
      uriCopyBtn.textContent = t("board.app_copy_uri_btn");
      uriWrap.appendChild(uriCopyBtn);
      box.appendChild(uriWrap);

      if (replyMd) {
        const replyWrap = document.createElement("div");
        replyWrap.style.marginTop = "12px";
        const replyLabel = document.createElement("div");
        replyLabel.className = "meta-cell-label";
        replyLabel.textContent = t("board.app_reply_markdown");
        replyWrap.appendChild(replyLabel);

        const replyArea = document.createElement("textarea");
        replyArea.id = "appAcceptedReplyMarkdown";
        replyArea.readOnly = true;
        replyArea.rows = 5;
        replyArea.value = replyMd;
        replyArea.textContent = replyMd;
        replyArea.setAttribute("readonly", "readonly");
        replyArea.style.width = "100%";
        replyArea.style.fontFamily = "var(--font-mono, monospace)";
        replyArea.style.fontSize = "12px";
        replyArea.style.marginTop = "4px";
        replyWrap.appendChild(replyArea);

        const replyCopyBtn = document.createElement("button");
        replyCopyBtn.type = "button";
        replyCopyBtn.id = "appCopyReplyBtn";
        replyCopyBtn.className = "btn btn-sm";
        replyCopyBtn.style.marginTop = "6px";
        replyCopyBtn.dataset.copyText = replyMd;
        replyCopyBtn.textContent = t("board.app_copy_reply_btn");
        replyWrap.appendChild(replyCopyBtn);
        box.appendChild(replyWrap);
      }

      const actionsRow = document.createElement("div");
      actionsRow.style.display = "flex";
      actionsRow.style.gap = "8px";
      actionsRow.style.marginTop = "14px";
      const doneBtn = document.createElement("button");
      doneBtn.type = "button";
      doneBtn.id = "appDoneCloseBtn";
      doneBtn.className = "btn btn-primary btn-sm";
      doneBtn.textContent = t("board.app_done_close");
      doneBtn.addEventListener("click", () => {
        if (inspectorDialog.open) inspectorDialog.close();
      });
      actionsRow.appendChild(doneBtn);
      box.appendChild(actionsRow);

      inspectorBody.appendChild(box);
    };

    const handleDecision = async (action) => {
      const form = document.getElementById("appReviewForm");
      if (!form) return;
      let roleVal = String(app.role_requested || "contributor");
      let msgVal = "";
      if (typeof FormData === "function" && typeof HTMLFormElement !== "undefined" && form instanceof HTMLFormElement) {
        const fd = new FormData(form);
        roleVal = String(fd.get("role") || roleVal);
        msgVal = String(fd.get("message") || "").trim();
      } else {
        const roleEl = form.querySelector('select[name="role"]') || form.querySelector("[name='role']");
        const msgEl = form.querySelector('input[name="message"]') || form.querySelector("[name='message']");
        if (roleEl && roleEl.value) roleVal = String(roleEl.value);
        if (msgEl && msgEl.value) msgVal = String(msgEl.value).trim();
      }
      const ident = getLocalIdentity();
      const payload = {
        action,
        application_id: app.application_id,
        role: roleVal,
        message: msgVal,
        reason: msgVal,
        by_handle: ident.handle,
      };
      try {
        const { res, data } = await apiPostJson(RUNTIME.applications_api, payload);
        if (!res.ok) {
          showToast(data.message || data.error || t("board.app_decision_failed", { action }), "error");
          return;
        }
        state.boardApplicationsData = null;
        if (action === "accept") {
          renderAcceptedInviteResult((data && data.result) || {});
          showToast(t("board.app_accepted_toast", { handle: app.github_handle }), "ok");
          void fetchBoardApplications(false);
          void refreshSnapshot(true);
          return;
        }
        if (inspectorDialog.open) inspectorDialog.close();
        await fetchBoardApplications(false);
        await refreshSnapshot(true);
        showToast(t("board.app_declined_toast", { handle: app.github_handle }), "warn");
      } catch (err) {
        showToast(t("board.app_endpoint_unreachable"), "error");
      }
    };
    const accBtn = document.getElementById("appAcceptBtn");
    if (accBtn) accBtn.addEventListener("click", () => handleDecision("accept"));
    const decBtn = document.getElementById("appDeclineBtn");
    if (decBtn) decBtn.addEventListener("click", () => handleDecision("decline"));
  }

  function renderBoard() {
    const el = document.getElementById("panel-board");
    if (!el) return;
    // Preserve in-progress compose draft & cursor if live auto-refresh triggers while typing
    const prevMsgEl = el.querySelector("#boardComposeMsg");
    const wasMsgFocused = prevMsgEl && document.activeElement === prevMsgEl;
    const prevSelStart = wasMsgFocused ? prevMsgEl.selectionStart : null;
    const prevSelEnd = wasMsgFocused ? prevMsgEl.selectionEnd : null;
    if (prevMsgEl) state.boardDraftMessage = prevMsgEl.value;
    const prevToEl = el.querySelector("#boardComposeTo");
    if (prevToEl) state.boardComposeTo = prevToEl.value;
    const prevKindEl = el.querySelector("#boardComposeKind");
    if (prevKindEl) state.boardComposeKind = prevKindEl.value;
    const prevReplyEl = el.querySelector("#boardComposeReplyTo");
    if (prevReplyEl) state.boardReplyTo = prevReplyEl.value;
    const prevThreadEl = el.querySelector("#boardComposeThreadId");
    if (prevThreadEl) state.boardThreadId = prevThreadEl.value;

    const b = SNAP.board || { active_count: 0, presence: [], recently_completed: [], messages: [], reservations: [], control: {}, archives: [] };
    const ident = getLocalIdentity();
    const isLeader = ident.role === "leader" || !((b.team_config && Array.isArray(b.team_config.members) && b.team_config.members.length));
    const pres = Array.isArray(b.presence) ? b.presence : [];
    const completed = Array.isArray(b.recently_completed) ? b.recently_completed : [];
    const activeMsgs = Array.isArray(b.messages) ? b.messages : [];
    const reservations = Array.isArray(b.reservations) ? b.reservations : [];
    const control = b.control || { paused: false };
    const archives = Array.isArray(b.archives) ? b.archives : [];
    const effAtt = getEffectiveHumanAttentionState();
    const humanAttItems = effAtt.items;
    const unreadHumanCount = effAtt.unreadCount;
    const modQueueAll = Array.isArray(b.moderation_queue) ? b.moderation_queue : [];
    const pendingModItems = modQueueAll.filter((m) => String(m.approval_state || "").toLowerCase() === "pending_moderation");

    const totalActiveMsgs = typeof b.total_messages === "number" ? b.total_messages : activeMsgs.length;
    const archivedMsgsCount = typeof b.archived_messages_count === "number"
      ? b.archived_messages_count
      : archives.reduce((acc, a) => acc + (Number(a.count) || 0), 0);
    const viewingArchive = Boolean(state.boardArchiveSelected && state.boardArchiveData);
    const viewingSearch = Boolean(state.boardSearchQuery && Array.isArray(state.boardSearchHits));
    const msgs = viewingSearch
      ? state.boardSearchHits
      : viewingArchive
      ? (state.boardArchiveData.messages || [])
      : activeMsgs;
    const q = (state.globalQuery || "").trim();

    const uniqueHosts = Array.from(new Set(pres.map((p) => p.host).filter(Boolean)));
    const uniqueTools = Array.from(new Set(pres.map((p) => p.tool || "cli").filter(Boolean)));
    const threadCounts = new Map();
    msgs.forEach((m) => {
      const tid = m.thread_id || m.id;
      threadCounts.set(tid, (threadCounts.get(tid) || 0) + 1);
    });
    const byMsgId = new Map(msgs.map((m) => [m.id, m]));

    const humanTargetRe = new RegExp(`@(?:owner|leader|humans|${ident.handle.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")})\\b`, "i");
    const isHumanOrEscalation = (m) => {
      const k = String(m.kind || "").toLowerCase();
      const st = String(m.sender_type || "").toLowerCase();
      return Boolean(m.needs_human || k === "escalation" || k === "checkin" || st.startsWith("human") || humanTargetRe.test(String(m.to || "")));
    };
    const isAgentMessage = (m) => {
      const st = String(m.sender_type || "agent").toLowerCase();
      return st === "agent" || !st.startsWith("human");
    };

    const filterDefs = [
      { key: "all", label: t("common.all"), match: () => true },
      { key: "human_escalations", label: t("board.filter_human_escalations"), match: isHumanOrEscalation },
      { key: "handoff", label: t("board.filter_handoff"), match: (m) => m.kind === "handoff" },
      { key: "qa", label: t("board.filter_qa"), match: (m) => m.kind === "question" || m.kind === "answer" },
      { key: "proposal", label: t("board.filter_proposal"), match: (m) => m.kind === "proposal" },
      { key: "debug", label: t("board.filter_debug"), match: (m) => m.kind === "debug" },
      { key: "warning", label: t("board.filter_warning"), match: (m) => m.kind === "warning" },
      { key: "request", label: t("board.filter_request"), match: (m) => m.kind === "request" },
      { key: "note", label: t("board.filter_note"), match: (m) => (m.kind || "note") === "note" || m.kind === "reservation" },
    ];
    const activeFilter = filterDefs.find((f) => f.key === state.boardKindFilter) || filterDefs[0];

    const filteredPres = pres.filter((p) =>
      !q || matchesQuery(`${p.agent} ${p.role || ""} ${p.tool || ""} ${p.user || ""} ${p.host || ""} ${p.epic || ""} ${p.card || ""} ${(p.owns_paths || []).join(" ")}`, q)
    );
    const filteredCompleted = completed.filter((p) =>
      !q || matchesQuery(`${p.agent} ${p.role || ""} ${p.tool || ""} ${p.user || ""} ${p.host || ""} ${p.epic || ""} ${p.last_card || ""} ${p.note || ""}`, q)
    );
    const filteredRes = reservations.filter((r) =>
      !q || matchesQuery(`${r.key} ${r.kind || ""} ${r.resource || ""} ${r.agent || ""} ${r.host || ""} ${r.note || ""}`, q)
    );
    const roomChannelState = buildFactoryRoomChannels(msgs, pres);
    const activeRoomChannel = roomChannelState.validIds.has(state.roomChannel) ? state.roomChannel : "all";
    state.roomChannel = activeRoomChannel;
    const channelMsgs = activeRoomChannel === "all"
      ? msgs
      : msgs.filter((m) => String(m.epic || m.to_epic || "").trim() === activeRoomChannel);
    const filteredMsgs = channelMsgs
      .filter((m) => activeFilter.match(m))
      .filter((m) => (!state.boardAgentOnly ? true : isAgentMessage(m)))
      .filter((m) =>
        !q || matchesQuery(`${m.id} ${m.from_agent} ${m.to} ${m.kind || ""} ${m.card || ""} ${m.epic || ""} ${m.message} ${(m.paths || []).join(" ")}`, q)
      )
      .slice()
      .sort((a, b2) => compareDates(a.ts, b2.ts, "desc", a.id, b2.id));

    const kpis = [
      {
        label: t("board.active_sessions"),
        val: pres.length,
        sub: pres.length
          ? t("board.tools_hosts_sub", { tools: uniqueTools.length, hosts: uniqueHosts.length || 1 })
          : completed.length
          ? t("board.recently_completed_sub", { count: completed.length })
          : t("board.all_quiet"),
        color: pres.length ? "var(--claimed)" : completed.length ? "var(--ok)" : "",
      },
      {
        label: t("board.kpi_active_reservations"),
        val: reservations.length,
        sub: t("board.kpi_reservations_sub"),
        color: reservations.length ? "var(--purple)" : "",
      },
      {
        label: t("board.kpi_messages"),
        val: totalActiveMsgs,
        sub: t("board.threads_sub", { count: threadCounts.size }) + (archivedMsgsCount ? ` · +${archivedMsgsCount} ${t("board.archived_suffix")}` : ""),
        color: "var(--accent)",
      },
      {
        label: completed.length && !pres.length ? t("board.recently_completed") : t("board.kpi_coordinators"),
        val: completed.length && !pres.length
          ? completed.length
          : pres.filter((p) => p.role === "coordinator" || p.role === "program-lead").length,
        sub: completed.length && !pres.length
          ? t("board.finished_released_sub")
          : t("board.completed_coordinators_sub", { count: completed.length }),
        color: "var(--ok)",
      },
    ];

    const rosterRows = filteredPres.length
      ? filteredPres
          .map((p) => {
            const role = p.role || "standalone";
            const cardUid = findItemUidByCardRef(p.epic, p.card);
            const cardCell = p.card
              ? cardUid
                ? `<button type="button" class="btn btn-sm" data-open-item="${esc(cardUid)}">${esc(p.card)}</button>`
                : `<span class="pill pill-mono">${esc(p.card)}</span>`
              : `<span style="color:var(--text-muted)">${esc(t("board.idle"))}</span>`;
            const pathsHtml = (p.owns_paths || []).length
              ? `<div class="meta-chip-list">${p.owns_paths.map((pth) => `<span class="pill pill-mono">${esc(pth)}</span>`).join("")}</div>`
              : '<span style="color:var(--text-muted)">—</span>';
            const wtBits = [p.branch ? `<code>${esc(p.branch)}</code>` : "", p.worktree ? `<span style="font-size:11.5px;color:var(--text-secondary)">${esc(p.worktree)}</span>` : ""].filter(Boolean).join("<br>");
            const seenTxt = typeof p.age_seconds === "number" ? formatRelativeAge(p.age_seconds) : formatTimestamp(p.last_seen);
            return `<tr>
              <td><span class="pulse-dot" style="margin-right:6px"></span><strong>${esc(p.agent)}</strong>${p.note ? `<div style="font-size:11.5px;color:var(--text-secondary);margin-top:2px">${esc(p.note)}</div>` : ""}</td>
              <td><span class="pill pill-role-${esc(role)}">${esc(role)}</span></td>
              <td><span class="pill pill-mono">${esc(p.tool || "cli")}</span></td>
              <td><code>${esc(p.user || "dev")}@${esc(p.host || "localhost")}</code></td>
              <td>${cardCell}${p.epic ? `<div style="font-size:11px;color:var(--text-muted);margin-top:2px">${esc(p.epic)}</div>` : ""}</td>
              <td>${pathsHtml}</td>
              <td>${wtBits || `<span style="color:var(--text-muted)">${esc(t("board.primary_wt"))}</span>`}</td>
              <td style="white-space:nowrap;color:var(--text-secondary)">${esc(seenTxt)}</td>
            </tr>`;
          })
          .join("")
      : `<tr><td colspan="8" class="empty-state">${esc(
          completed.length
            ? t("board.all_sessions_finished_empty")
            : t("board.no_active_sessions")
        )}</td></tr>`;

    const completedSectionHtml = filteredCompleted.length
      ? `<div class="panel" style="margin-bottom:16px;border-color:color-mix(in srgb, var(--ok) 40%, var(--border))">
          <h2 class="section-heading">
            <span>${esc(t("board.recently_completed_heading"))}</span>
            <span class="pill pill-ready">✓ ${esc(t("board.finished_count", { count: filteredCompleted.length }))}</span>
          </h2>
          <div class="board-table-wrap">
            <table class="data-table">
              <thead>
                <tr>
                  <th>${esc(t("board.col_agent"))}</th>
                  <th>${esc(t("trust.col_role"))}</th>
                  <th>${esc(t("board.col_tool"))}</th>
                  <th>${esc(t("board.col_user_host"))}</th>
                  <th>${esc(t("board.col_completed_card"))}</th>
                  <th>${esc(t("board.col_completion_note"))}</th>
                  <th>${esc(t("board.col_finished"))}</th>
                </tr>
              </thead>
              <tbody>
                ${filteredCompleted
                  .map((p) => {
                    const role = p.role || "standalone";
                    const doneCard = p.last_card || p.card || "";
                    const cardUid = findItemUidByCardRef(p.epic, doneCard);
                    const cardCell = doneCard
                      ? cardUid
                        ? `<button type="button" class="btn btn-sm" data-open-item="${esc(cardUid)}">${esc(doneCard)}</button>`
                        : `<span class="pill pill-mono">${esc(doneCard)}</span>`
                      : '<span style="color:var(--text-muted)">—</span>';
                    const ageTxt = typeof p.age_seconds === "number" ? formatRelativeAge(p.age_seconds) : formatTimestamp(p.released_at || p.last_seen);
                    return `<tr>
                      <td><strong>${esc(p.agent)}</strong></td>
                      <td><span class="pill pill-role-${esc(role)}">${esc(role)}</span></td>
                      <td><span class="pill pill-mono">${esc(p.tool || "cli")}</span></td>
                      <td><code>${esc(p.user || "dev")}@${esc(p.host || "localhost")}</code></td>
                      <td>${cardCell}${p.epic ? `<div style="font-size:11px;color:var(--text-muted);margin-top:2px">${esc(p.epic)}</div>` : ""}</td>
                      <td style="font-size:12.5px;color:var(--text-secondary)">${esc(p.note || t("board.released_cleanly"))}</td>
                      <td style="white-space:nowrap;color:var(--text-secondary)">${esc(ageTxt)}</td>
                    </tr>`;
                  })
                  .join("")}
              </tbody>
            </table>
          </div>
        </div>`
      : "";

    const resCards = filteredRes.length
      ? filteredRes
          .map((r) => {
            const ttlText = typeof r.remaining_seconds === "number" ? formatRemainingTtl(r.remaining_seconds) : formatTimestamp(r.expires_at);
            return `<div class="board-res-card">
              <div class="board-res-head">
                <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;min-width:0">
                  <span class="pill pill-kind-reservation">${esc(r.kind || "lock")}</span>
                  <code style="font-size:12.5px;font-weight:600;overflow-wrap:anywhere">${esc(r.key || r.resource)}</code>
                </div>
                <span class="pill pill-prio">${esc(ttlText)}</span>
              </div>
              ${r.note ? `<div class="board-res-note">${esc(r.note)}</div>` : ""}
              <div class="board-res-meta">
                <span>${esc(t("board.held_by"))} <strong>${esc(r.agent)}</strong></span>
                ${r.host ? `<span>· ${esc(r.host)}</span>` : ""}
                ${r.expires_at ? `<span>· ${esc(t("board.expires_prefix"))} ${esc(r.expires_at)}</span>` : ""}
              </div>
            </div>`;
          })
          .join("")
      : "";

    const msgCards = filteredMsgs.length
      ? filteredMsgs
          .map((m) => {
            const kind = String(m.kind || "note").toLowerCase();
            const isReply = Boolean(m.reply_to);
            const tid = m.thread_id || m.id;
            const tCount = threadCounts.get(tid) || 1;
            const parentMsg = isReply ? byMsgId.get(m.reply_to) : null;
            const cardUid = findItemUidByCardRef(m.epic, m.card);
            const cardPill = m.card
              ? cardUid
                ? `<button type="button" class="btn btn-sm" data-open-item="${esc(cardUid)}">${esc(m.card)}</button>`
                : `<span class="pill pill-mono">${esc(m.card)}</span>`
              : "";
            const srcPill = m.source && m.source !== "active"
              ? `<span class="pill pill-mono" title="${esc(t("board.archived_chunk_title"))}">${esc(m.source)}</span>`
              : "";
            const pathsRow = (m.paths || []).length
              ? `<div class="meta-chip-list" style="margin-top:4px">${m.paths.map((p) => `<span class="pill pill-mono">${esc(p)}</span>`).join("")}</div>`
              : "";
            return `<article class="board-msg-card is-kind-${esc(kind)}${isReply ? " is-reply" : ""}" data-open-board-msg="${esc(m.id)}" title="${esc(t("board.open_msg_tray_title"))}">
              <div class="board-msg-head">
                <div class="board-msg-meta">
                  ${srcPill}
                  <span class="pill pill-kind-${esc(kind)}">${esc(kind)}</span>
                  <strong>${esc(m.from_agent)}</strong>
                  <span style="color:var(--text-muted)">→</span>
                  <span class="pill pill-mono">${esc(m.to || "@all")}</span>
                  ${m.epic ? `<span class="pill pill-mono">#${esc(m.epic)}</span>` : ""}
                  ${isReply ? `<span class="pill pill-mono" title="${esc(t("board.replying_to_title", { id: m.reply_to }))}">↳ ${esc(t("board.reply_to_agent", { agent: parentMsg ? parentMsg.from_agent : m.reply_to }))}</span>` : ""}
                  ${tCount > 1 && !isReply ? `<span class="pill">${esc(t("board.thread_count_badge", { count: tCount }))}</span>` : ""}
                  ${cardPill}
                </div>
                <div class="board-msg-meta">
                  ${m.id ? `<button type="button" class="pill pill-mono msg-id-copy-btn" data-copy-msg-id="${esc(m.id)}" title="${esc(t("board.copy_msg_id_title"))}">${esc(m.id)} ⧉</button>` : ""}
                  <span>${esc(m.ts || "")}</span>
                  ${m.from_tool ? `<span class="pill pill-mono">${esc(m.from_tool)}</span>` : ""}
                  ${m.from_host ? `<span>${esc(m.from_host)}</span>` : ""}
                  ${
                    RUNTIME.writable && RUNTIME.board_post_api && !viewingArchive
                      ? `<button type="button" class="btn btn-sm" data-board-reply-id="${esc(m.id)}" data-board-reply-to="@${esc(m.from_agent)}" data-board-thread-id="${esc(tid)}" data-board-reply-epic="${esc(m.epic || m.to_epic || "")}">${esc(t("board.reply_btn"))}</button>`
                      : ""
                  }
                </div>
              </div>
              <div class="board-msg-body" data-room-msg-idx="${esc(m.id || "")}">${esc(m.message)}</div>
              ${pathsRow}
            </article>`;
          })
          .join("")
      : `<div class="empty-state">${esc(activeRoomChannel === "all" ? t("board.no_matching_messages") : t("board.room_channel_empty", { channel: activeRoomChannel }))}</div>`;

    // Right Rail 1: Direct to You / Human Attention Panel
    const hasEscalation = humanAttItems.some((it) => it._effectiveUnread && ((it.attention_reasons || []).includes("escalation") || (it.attention_reasons || []).includes("needs_human") || it.kind === "escalation"));
    const zeroActiveAttention = unreadHumanCount === 0 && humanAttItems.length === 0;
    const isAttCollapsed = zeroActiveAttention || (state.humanAttentionCollapsed === null ? unreadHumanCount === 0 : state.humanAttentionCollapsed);

    let humanAttentionHtml = "";
    if (zeroActiveAttention) {
      humanAttentionHtml = `<div class="panel board-attention-panel is-collapsed" id="boardHumanAttentionPanel">
        <div class="board-attention-compact">
          <span>✓ <strong>${esc(t("board.direct_inbox"))}</strong> (<code>@${esc(ident.handle)}</code>) — ${esc(t("board.zero_unread_summary"))}</span>
          <span class="pill">${esc(t("board.all_caught_up"))}</span>
        </div>
      </div>`;
    } else if (isAttCollapsed) {
      humanAttentionHtml = `<div class="panel board-attention-panel is-collapsed" id="boardHumanAttentionPanel">
        <div class="board-attention-compact">
          <span><strong>${esc(t("board.direct_inbox"))}</strong> (<code>@${esc(ident.handle)}</code>) · ${esc(t("board.zero_unread_short"))} · ${esc(t("board.recent_count", { count: humanAttItems.length }))}</span>
          <button type="button" class="btn btn-sm" id="toggleHumanAttBtn">${esc(t("board.show_count", { count: humanAttItems.length }))}</button>
        </div>
      </div>`;
    } else {
      const sortedAtt = humanAttItems
        .slice()
        .sort((a, b2) => compareDates(a.ts, b2.ts, "desc", a.id, b2.id));
      humanAttentionHtml = `<div class="panel board-attention-panel ${unreadHumanCount > 0 ? "has-unread" : ""} ${hasEscalation ? "has-escalation" : ""}" id="boardHumanAttentionPanel">
        <h2 class="section-heading">
          <span>${esc(t("board.direct_inbox"))} (<code>@${esc(ident.handle)}</code>)</span>
          <span class="toolbar-group">
            ${unreadHumanCount > 0 ? `<span class="pill pill-held">${esc(t("board.unread_count", { count: unreadHumanCount }))}</span>` : `<span class="pill">${esc(t("board.zero_unread_short"))}</span>`}
            ${
              unreadHumanCount > 0
                ? `<button type="button" class="btn btn-sm" id="ackAllHumanAttBtn" title="${esc(RUNTIME.writable ? t("board.ack_all_writable_title") : t("board.ack_all_ro_title"))}">${esc(t("board.mark_all_read"))}</button>`
                : ""
            }
            ${unreadHumanCount === 0 ? `<button type="button" class="btn btn-sm" id="toggleHumanAttBtn">${esc(t("board.collapse_btn"))}</button>` : ""}
          </span>
        </h2>
        <div class="list-stack" style="max-height:320px;overflow-y:auto">
          ${sortedAtt
            .map((it) => {
              const reasons = Array.isArray(it.attention_reasons) ? it.attention_reasons : [];
              const isEsc = reasons.includes("escalation") || reasons.includes("needs_human") || it.kind === "escalation";
              const actionable = isActionableBoardMessage(it);
              const intentPill = actionable
                ? `<span class="pill pill-intent-action">${esc(t("board.intent_action"))}</span>`
                : `<span class="pill pill-intent-fyi">${esc(t("board.intent_fyi"))}</span>`;
              const tid = it.thread_id || it.id;
              return `<div class="attention-item ${it._effectiveUnread ? "is-unread" : ""} ${actionable ? "is-action-needed" : "is-fyi"} ${isEsc ? "is-escalation" : ""}" data-open-board-msg="${esc(it.id)}" title="${esc(t("board.open_mark_read_title"))}">
                <div class="attention-item-head">
                  <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">
                    <strong>${esc(it.from_agent || "agent")}</strong>
                    <span class="pill pill-kind-${esc(String(it.kind || "note").toLowerCase())}">${esc(it.kind || "note")}</span>
                    ${intentPill}
                    ${reasons.map((r) => `<span class="pill ${r === "escalation" || r === "needs_human" ? "pill-danger" : "pill-mono"}">${esc(r)}</span>`).join("")}
                    ${it._effectiveUnread ? `<span class="pill pill-held">${esc(t("board.unread"))}</span>` : ""}
                  </div>
                  <span style="color:var(--text-muted)">${esc(it.ts || "")}</span>
                </div>
                <div style="font-size:13px;line-height:1.45">${esc(it.message || "")}</div>
                <div class="attention-item-actions">
                  ${
                    RUNTIME.writable && RUNTIME.board_post_api
                      ? `<button type="button" class="btn btn-primary btn-sm" data-board-reply-id="${esc(it.id)}" data-board-reply-to="@${esc(it.from_agent)}" data-board-thread-id="${esc(tid)}" data-board-reply-epic="${esc(it.epic || it.to_epic || "")}">${esc(t("board.reply_btn"))}</button>`
                      : ""
                  }
                  ${
                    it._effectiveUnread
                      ? `<button type="button" class="btn btn-sm" data-ack-human-id="${esc(it.id)}" title="${esc(RUNTIME.writable ? t("board.mark_read_on_board_title") : t("board.mark_read_ro_title"))}">✓ ${esc(t("board.mark_read"))}</button>`
                      : ""
                  }
                  ${it.card && findItemUidByCardRef(it.epic, it.card) ? `<button type="button" class="btn btn-sm" data-open-item="${esc(findItemUidByCardRef(it.epic, it.card))}">${esc(it.card)}</button>` : ""}
                </div>
              </div>`;
            })
            .join("")}
        </div>
      </div>`;
    }

    // Right Rail 2: Moderation Queue Panel (Leader sees pending; contributor sees own pending/rejected only)
    const visibleModItems = isLeader
      ? modQueueAll.filter((m) => String(m.approval_state || "").toLowerCase() === "pending_moderation")
      : modQueueAll.filter((m) => {
          const st = String(m.approval_state || "").toLowerCase();
          const isMine =
            String(m.from_agent || "").toLowerCase() === ident.handle.toLowerCase() ||
            (m.from_uid && m.from_uid === ident.uid);
          return (st === "pending_moderation" || st === "rejected") && isMine;
        });
    let moderationHtml = "";
    if (visibleModItems.length > 0) {
      const pendingVisibleCount = visibleModItems.filter(
        (m) => String(m.approval_state || "").toLowerCase() === "pending_moderation"
      ).length;
      const badgeText = isLeader
        ? t("board.pending_count", { count: pendingVisibleCount })
        : t("board.items_count", { count: visibleModItems.length });
      moderationHtml = `<div class="panel board-moderation-panel" id="boardModerationPanel">
        <h2 class="section-heading">
          <span>${esc(t("board.moderation_queue"))}</span>
          <span class="pill pill-private">${esc(badgeText)}</span>
        </h2>
        <div class="list-stack" style="max-height:280px;overflow-y:auto">
          ${visibleModItems
            .map((item) => {
              const st = String(item.approval_state || "pending_moderation").toLowerCase();
              const isEditing = state.editingModItemId === item.id;
              return `<div class="moderation-item">
                <div class="attention-item-head">
                  <div>
                    <strong>@${esc(item.from_agent || "member")}</strong> → <code>${esc(item.to || "@all")}</code>
                    <span class="pill">${esc(item.kind || "note")}</span>
                    <span class="pill ${st === "rejected" ? "pill-danger" : "pill-held"}">${esc(st)}</span>
                  </div>
                  <span style="color:var(--text-muted)">${esc(item.ts || "")}</span>
                </div>
                ${
                  isEditing
                    ? `<textarea class="mod-edit-textarea" id="modEditInput-${esc(item.id)}" rows="3" style="width:100%;padding:6px 8px;border:1px solid var(--border-strong);border-radius:var(--radius-sm);background:var(--bg-elevated)">${esc(state.editingModText || item.message || "")}</textarea>`
                    : `<div style="font-size:13px">${esc(item.message || "")}</div>`
                }
                ${item.moderation_reason ? `<div style="font-size:11.5px;color:var(--danger)">${esc(t("board.mod_note_prefix"))} ${esc(item.moderation_reason)}</div>` : ""}
                ${
                  isLeader && RUNTIME.writable && RUNTIME.board_moderate_api && st === "pending_moderation"
                    ? `<div class="attention-item-actions">
                        ${
                          isEditing
                            ? `<button type="button" class="btn btn-ok btn-sm" data-mod-save-edit="${esc(item.id)}">${esc(t("board.mod_save_approve"))}</button>
                               <button type="button" class="btn btn-sm" data-mod-cancel-edit>${esc(t("common.cancel"))}</button>`
                            : `<button type="button" class="btn btn-ok btn-sm" data-mod-approve="${esc(item.id)}">${esc(t("board.mod_approve_send"))}</button>
                               <button type="button" class="btn btn-sm" data-mod-start-edit="${esc(item.id)}">${esc(t("board.mod_edit_approve"))}</button>
                               <button type="button" class="btn btn-danger btn-sm" data-mod-reject="${esc(item.id)}">${esc(t("board.mod_reject"))}</button>`
                        }
                      </div>`
                    : ""
                }
              </div>`;
            })
            .join("")}
        </div>
      </div>`;
    }

    const humanRoster = collectTeamMembers(b, ident);
    const humanHandles = humanRoster.map((m) => `@${m.handle}`);
    const agentSuggestions = Array.from(new Set(["@all", ...humanHandles, ...pres.map((p) => `@${p.agent}`)]));
    const teamModeLabel = String((b.team_config && b.team_config.mode) || (humanRoster.length > 1 ? "multi_user" : "solo"));
    const humanRosterPanelHtml = `<div class="panel" style="margin-bottom:16px">
      <h2 class="section-heading">
        <span>${esc(t("board.team_members"))}</span>
        <span class="toolbar-group">
          <span class="pill">${esc(t("board.people_mode", { count: humanRoster.length, mode: teamModeLabel }))}</span>
          <button type="button" class="btn btn-sm btn-action" id="openTeamRosterManageBtn" title="${esc(t("board.invite_manage_title"))}">👥 ${esc(t("board.invite_manage_btn"))}</button>
        </span>
      </h2>
      <div class="board-team-grid">
        ${humanRoster
          .map((m) => {
            const isLeaderMember = m.role === "leader";
            const roleBadge = isLeaderMember
              ? `<span class="pill pill-leader">★ ${esc(t("trust.role_leader"))}</span>`
              : `<span class="pill">${esc(m.role || "member")}</span>`;
            const youBadge = m.is_self ? `<span class="pill pill-mono">${esc(t("trust.you"))}</span>` : "";
            const agentsLine = m.active_agents.length
              ? `${esc(t("board.active_agents_prefix"))} ${m.active_agents.map((a) => `<code>${esc(a)}</code>`).join(", ")}`
              : esc(t("board.no_active_agents"));
            const contactBtn =
              RUNTIME.writable && RUNTIME.board_post_api
                ? `<button type="button" class="btn btn-sm btn-action" data-board-dm-human="${esc(m.handle)}" title="${esc(t("board.dm_human_title", { handle: m.handle }))}">💬 ${esc(t("board.message_handle_btn", { handle: m.handle }))}</button>`
                : `<button type="button" class="btn btn-sm" data-copy-text="@${esc(m.handle)}" title="${esc(t("board.copy_handle_title", { handle: m.handle }))}">${esc(t("board.copy_handle_btn", { handle: m.handle }))}</button>`;
            return `<div class="board-team-card${isLeaderMember ? " is-leader" : ""}">
              <div class="board-team-head">
                <div>
                  <div class="board-team-name">
                    <span class="team-online-dot${m.online ? " is-online" : ""}" title="${esc(m.online ? t("board.online_recent") : t("board.offline"))}"></span>
                    <span>${esc(m.display_name || m.handle)}</span>
                  </div>
                  <div class="board-team-handle">@${esc(m.handle)}</div>
                </div>
                <div style="display:flex;align-items:center;gap:4px;flex-wrap:wrap;justify-content:flex-end">
                  ${roleBadge}
                  ${youBadge}
                </div>
              </div>
              <div class="board-team-meta">
                <span>${esc(t("trust.col_host"))}: <code>${esc(m.host || "—")}</code> · ${esc(t("trust.col_last_seen"))}: ${esc(m.last_seen || "—")}</span>
                <span>${agentsLine}</span>
              </div>
              <div class="board-team-actions">
                <span style="font-size:11px;color:var(--text-muted)">${esc(m.online ? t("board.online") : t("board.offline"))}</span>
                ${contactBtn}
              </div>
            </div>`;
          })
          .join("")}
      </div>
    </div>`;
    const pausedComposeBanner = control.paused
      ? `<div class="board-compose-paused-note" role="status">
          <strong>⏸ ${esc(t("board.compose_paused_prefix"))}</strong> ${esc(t("board.compose_paused_body"))}
        </div>`
      : "";

    const roomMentionsBarHtml = agentSuggestions.length
      ? `<div class="room-mentions-bar" id="boardRoomMentionsBar">
          <span style="color:var(--text-secondary);font-weight:600">${esc(t("board.room_mentions_label"))}</span>
          ${agentSuggestions
            .slice(0, 12)
            .map((a) => `<button type="button" class="room-mention-chip" data-room-mention="${esc(a)}">${esc(a)}</button>`)
            .join("")}
        </div>`
      : "";

    const composeEpicBanner = activeRoomChannel !== "all" ? activeRoomChannel : String(state.boardReplyEpic || "").trim();
    const composeHtml =
      RUNTIME.writable && RUNTIME.board_post_api
        ? `<div class="panel">
            <h2 class="section-heading">
              <span>${esc(t("board.compose_heading"))}</span>
              <span class="pill pill-writable">${esc(t("board.as_handle", { handle: ident.handle }))}</span>
            </h2>
            ${pausedComposeBanner}
            <div id="boardRoomChannelNote" class="room-channel-badge-note" style="margin-bottom:6px;${composeEpicBanner ? "" : "display:none"}">${composeEpicBanner ? esc(t("board.room_to_epic_hint", { epic: composeEpicBanner })) : ""}</div>
            ${roomMentionsBarHtml}
            <form id="boardTabPostForm" class="board-compose-form">
              <input id="boardComposeThreadId" name="thread_id" type="hidden" value="${esc(state.boardThreadId || "")}">
              <div class="board-compose-row">
                <label>${esc(t("board.meta_to"))}
                  <input id="boardComposeTo" name="to" type="text" list="boardAgentOptions" value="${esc(state.boardComposeTo || "@all")}" placeholder="${esc(t("board.to_placeholder"))}">
                  <datalist id="boardAgentOptions">
                    ${agentSuggestions.map((a) => `<option value="${esc(a)}"></option>`).join("")}
                  </datalist>
                </label>
                <label>${esc(t("board.kind_label"))}
                  <select id="boardComposeKind" name="kind">
                    ${["note", "handoff", "question", "answer", "proposal", "debug", "warning", "request", "reservation", "directive", "escalation"]
                      .map((k) => `<option value="${k}" ${state.boardComposeKind === k ? "selected" : ""}>${k}</option>`)
                      .join("")}
                  </select>
                </label>
                <label>${esc(t("board.reply_to_label"))}
                  <input id="boardComposeReplyTo" name="reply_to" type="text" list="boardReplyToOptions" value="${esc(state.boardReplyTo || "")}" placeholder="${esc(t("board.reply_to_placeholder"))}">
                  <datalist id="boardReplyToOptions">
                    ${msgs
                      .filter((m) => m && m.id)
                      .slice(0, 60)
                      .map((m) => {
                        const preview = String(m.message || "").replace(/\s+/g, " ").slice(0, 64);
                        return `<option value="${esc(m.id)}">${esc(m.from_agent || "agent")} (${esc(m.kind || "note")}): ${esc(preview)}</option>`;
                      })
                      .join("")}
                  </datalist>
                </label>
              </div>
              <label>${esc(t("board.message_label"))}
                <textarea id="boardComposeMsg" name="message" required placeholder="${esc(t("board.compose_placeholder"))}">${esc(state.boardDraftMessage || "")}</textarea>
              </label>
              <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap">
                <span style="font-size:11.5px;color:var(--text-muted)">${esc(t("board.persisted_hint"))} <code>.eos-board/</code> · <code>epic.py board sync</code></span>
                <button type="submit" class="btn btn-primary btn-sm">${esc(t("board.post_message_btn"))}</button>
              </div>
            </form>
          </div>`
        : `<div class="panel">
            <h2 class="section-heading">
              <span>${esc(t("board.cli_heading"))}</span>
              <span class="pill">${esc(t("board.readonly_view"))}</span>
            </h2>
            ${pausedComposeBanner}
            <p style="margin:0 0 8px;font-size:12.5px;color:var(--text-secondary)">${esc(t("board.readonly_cli_hint"))} <code>epic.py site serve --writable</code>:</p>
            <pre style="margin:0;padding:10px 12px;border-radius:var(--radius-sm);background:#0f172a;color:#e2e8f0;font-size:11.5px;overflow-x:auto"><code>python eos/epic.py board post --from ${esc(ident.handle)} --to @coordinator-b --kind question --message "Ready to merge OTLP schema?"
python eos/epic.py board pause --message "Finish current step and hold for review"
python eos/epic.py board search "SummaryRecord"</code></pre>
          </div>`;

    const archiveSelectHtml =
      RUNTIME.board_archive_read_api && archives.length
        ? `<select id="boardArchiveSelect" aria-label="${esc(t("board.archive_select_aria"))}">
            <option value="" ${!state.boardArchiveSelected ? "selected" : ""}>${esc(t("board.active_board_opt", { count: totalActiveMsgs }))}</option>
            ${archives
              .map(
                (a) =>
                  `<option value="${esc(a.id)}" ${state.boardArchiveSelected === a.id ? "selected" : ""}>${esc(t("board.archive_opt", { id: a.id, epic: a.epic || "general", count: a.count || 0 }))}</option>`
              )
              .join("")}
          </select>`
        : "";

    const foldFooterHtml =
      !viewingSearch && (b.has_more_active || archives.length > 0)
        ? `<div class="board-fold-footer">
            <span>
              ${b.has_more_active ? `${esc(t("board.showing_latest", { shown: activeMsgs.length, total: totalActiveMsgs }))} ` : ""}
              ${
                archives.length
                  ? `${esc(t("board.archived_chunks_summary", { chunks: archives.length, msgs: archivedMsgsCount }))} <code>${esc(b.archive_index_path || ".eos-board/archive/index.json")}</code>.`
                  : ""
              }
            </span>
            <span>${esc(t("board.use_search_above"))} <code>epic.py board search "&lt;query&gt;"</code></span>
          </div>`
        : "";

    const identityPillLabel = ident.role === "leader"
      ? `@${ident.handle} ★ ${t("trust.role_leader")}`
      : `@${ident.handle} · ${ident.role || t("trust.role_member")}`;

    const controlBarHtml = `<div class="board-control-bar">
      <div class="board-control-group">
        <button type="button" class="identity-pill-btn" id="openGovernanceModalBtn" title="${esc(t("board.gov_btn_title"))}">${esc(identityPillLabel)}</button>
        <button type="button" class="btn btn-sm btn-action" id="openTeamInvitesBtn" title="${esc(t("board.team_invites_title"))}">👥 ${esc(t("board.team_invites_btn"))}</button>
        ${
          LIVE_API
            ? `<label class="auto-refresh-toggle">
                <input id="boardAutoRefreshChk" type="checkbox" ${state.autoRefresh ? "checked" : ""}>
                <span>${esc(t("board.live_auto_refresh"))}</span>
              </label>
              <span class="pill ${state.autoRefresh ? "pill-live" : ""}">${esc(state.autoRefresh ? t("board.live_3s") : t("board.manual_refresh"))}</span>`
            : `<span class="pill">${esc(t("board.static_snapshot"))}</span>`
        }
        ${control.paused ? `<span class="pill pill-danger">⏸ ${esc(t("board.status_paused"))}</span>` : `<span class="pill pill-ready">${esc(t("board.status_running"))}</span>`}
      </div>
      <div class="board-control-group">
        ${
          RUNTIME.writable && RUNTIME.board_pause_api
            ? control.paused
              ? `<button type="button" class="btn btn-ok btn-sm" data-open-board-resume>▶ ${esc(t("board.resume_metaswarms"))}</button>`
              : `<button type="button" class="btn btn-danger btn-sm" data-open-board-pause>⏸ ${esc(t("board.pause_all_btn"))}</button>`
            : ""
        }
        ${
          RUNTIME.writable && RUNTIME.board_archive_api
            ? `<button type="button" class="btn btn-sm" data-open-board-archive>${esc(t("board.archive_modal_title"))}</button>`
            : ""
        }
      </div>
    </div>`;

    const sentinelsList = Array.isArray(SNAP.sentinels) ? SNAP.sentinels : [];
    const sentinelsSectionHtml = sentinelsList.length
      ? `<div class="panel" style="margin-bottom:16px" data-collapse-key="board:sentinels">
          <div class="pane-header-bar">
            <h2 class="section-heading">
              <span>${esc(t("board.sentinels"))}</span>
              <span class="pill">${sentinelsList.length}</span>
            </h2>
            ${RUNTIME.sentinels_api ? `<button type="button" class="btn btn-sm" id="refreshSentinelsBtn" style="margin-left:auto">↻ ${esc(t("common.refresh"))}</button>` : ""}
          </div>
          <div class="sentinel-grid">
            ${sentinelsList
              .map((sn) => {
                const st = String(sn.status || "PENDING").toUpperCase();
                const stLow = st.toLowerCase();
                const shortSha = sn.head_sha ? String(sn.head_sha).slice(0, 12) : "";
                const epicsTxt = Array.isArray(sn.completed_epics) && sn.completed_epics.length ? sn.completed_epics.join(", ") : "";
                return `<div class="sentinel-card is-${esc(stLow)}">
                  <div style="display:flex;align-items:center;justify-content:space-between;gap:6px;flex-wrap:wrap">
                    <strong style="font-size:13.5px">${esc(sn.slug || "sentinel")}</strong>
                    <span class="pill pill-sentinel-${esc(stLow)}">${esc(st)}</span>
                  </div>
                  <div style="display:flex;gap:5px;flex-wrap:wrap;font-size:11.5px">
                    <span class="pill ${sn.ci_verified_green ? "pill-ready" : "pill-held"}">${sn.ci_verified_green ? `✓ ${esc(t("board.sentinel_ci_green"))}` : esc(t("board.sentinel_ci_unverified"))}</span>
                    ${shortSha ? `<span class="pill pill-mono" title="${esc(sn.head_sha)}">HEAD ${esc(shortSha)}</span>` : ""}
                    ${sn.by_agent ? `<span class="pill">${esc(t("board.by_prefix"))} ${esc(sn.by_agent)}</span>` : ""}
                  </div>
                  ${epicsTxt ? `<div style="font-size:11.5px;color:var(--text-secondary)">${esc(t("tabs.epics"))}: <code>${esc(epicsTxt)}</code></div>` : ""}
                  ${sn.error_summary ? `<div style="font-size:12px;color:var(--danger)"><strong>${esc(t("board.error_prefix"))}</strong> ${esc(sn.error_summary)}</div>` : ""}
                  ${sn.notes ? `<div style="font-size:12px;color:var(--text-secondary)">${esc(sn.notes)}</div>` : ""}
                  ${sn.updated_at_utc ? `<div style="font-size:11px;color:var(--text-muted)">${esc(t("board.updated_prefix"))} ${esc(sn.updated_at_utc)}</div>` : ""}
                  ${
                    RUNTIME.writable && RUNTIME.sentinels_api
                      ? `<div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:4px">
                          <button type="button" class="btn btn-sm btn-ok" data-sentinel-set-ready="${esc(sn.slug)}">${esc(t("board.set_ready"))}</button>
                          <button type="button" class="btn btn-sm btn-danger" data-sentinel-set-blocked="${esc(sn.slug)}">${esc(t("board.set_blocked"))}</button>
                          <button type="button" class="btn btn-sm" data-sentinel-clear="${esc(sn.slug)}">${esc(t("common.clear"))}</button>
                        </div>`
                      : ""
                  }
                </div>`;
              })
              .join("")}
          </div>
        </div>`
      : "";

    const orch = SNAP.orchestrator || null;
    const showOrchCard = Boolean((orch && orch.enabled) || humanRoster.length > 1);
    let orchestratorSectionHtml = "";
    if (showOrchCard) {
      const o = orch || {};
      const pol = o.effective_policy || o.policy || {};
      const cb = o.circuit_breaker || pol.circuit_breaker || {};
      const cbTripped = Boolean(cb.tripped);
      const cbReasons = Array.isArray(cb.reasons) ? cb.reasons : [];
      const adjudications = Array.isArray(o.recent_adjudications) ? o.recent_adjudications : [];
      const skepticAudits = Array.isArray(o.recent_skeptic_audits) ? o.recent_skeptic_audits : [];
      const pendingEsc = Array.isArray(o.pending_escalations) ? o.pending_escalations : [];
      const ceilingLabel = [
        pol.has_master_policy ? t("board.orch_master_policy") : null,
        pol.has_parent_policy ? t("board.orch_parent_policy") : null,
        t("board.orch_project_policy"),
      ].filter(Boolean).join(" + ");
      orchestratorSectionHtml = `<div class="panel" style="margin-bottom:16px" data-collapse-key="board:orchestrator">
        <div class="pane-header-bar">
          <h2 class="section-heading">
            <span>${esc(t("board.master_orchestrator"))}</span>
            <span class="pill ${o.enabled ? "pill-ready" : ""}">${o.enabled ? esc(o.mode || t("board.enabled")) : esc(t("board.orch_standby"))}</span>
            <span class="pill ${cbTripped ? "pill-danger" : "pill-ready"}">${cbTripped ? `⚠ ${esc(t("board.cb_tripped"))}` : esc(t("board.cb_ok"))}</span>
          </h2>
          ${RUNTIME.orchestrator_api ? `<button type="button" class="btn btn-sm" id="refreshOrchestratorBtn" style="margin-left:auto">↻ ${esc(t("common.refresh"))}</button>` : ""}
        </div>
        <div class="orchestrator-kv-grid">
          <div class="orchestrator-kv-cell"><div class="meta-cell-label">${esc(t("board.orch_effective_ceiling"))}</div><div><strong>${esc(ceilingLabel)}</strong></div></div>
          <div class="orchestrator-kv-cell"><div class="meta-cell-label">${esc(t("board.orch_leader"))}</div><div><code>@${esc(pol.root_human_handle || ident.handle)}</code> · ${esc(pol.leader_type || "human")}</div></div>
          <div class="orchestrator-kv-cell"><div class="meta-cell-label">${esc(t("board.orch_escalation_target"))}</div><div><code>${esc(pol.escalation_target || "owner_inbox")}</code> (${esc(t("board.orch_max_depth", { depth: pol.max_escalation_depth != null ? pol.max_escalation_depth : 3 }))})</div></div>
          <div class="orchestrator-kv-cell"><div class="meta-cell-label">${esc(t("board.orch_pending_escalations"))}</div><div><strong>${esc(String(pendingEsc.length || o.pending_inbox_count || 0))}</strong></div></div>
        </div>
        ${cbReasons.length ? `<div style="font-size:12px;color:var(--danger);margin-bottom:8px">${esc(t("board.cb_reasons_prefix"))} ${cbReasons.map((r) => esc(r)).join("; ")}</div>` : ""}
        ${
          pendingEsc.length
            ? `<div style="margin-bottom:8px">
                <strong style="font-size:12.5px">${esc(t("board.orch_pending_wait", { count: pendingEsc.length }))}</strong>
                <div class="list-stack" style="margin-top:4px">
                  ${pendingEsc
                    .slice(0, 6)
                    .map((pe) => `<div class="list-row" style="cursor:default"><div><strong>${esc(pe.action || pe.id || "escalation")}</strong> — ${esc(pe.reason || pe.summary || JSON.stringify(pe))}</div><span class="pill pill-held">${esc(t("board.waiting"))}</span></div>`)
                    .join("")}
                </div>
              </div>`
            : ""
        }
        ${
          adjudications.length || skepticAudits.length
            ? `<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:10px">
                ${
                  adjudications.length
                    ? `<div>
                        <strong style="font-size:12.5px">${esc(t("board.orch_recent_adj", { count: adjudications.length }))}</strong>
                        <div class="list-stack" style="margin-top:4px">
                          ${adjudications
                            .slice(0, 4)
                            .map((adj) => `<div class="list-row" style="cursor:default"><div><strong>${esc(adj.action || adj.topic || adj.id || "adjudication")}</strong><div class="list-row-meta">${esc(adj.tier || adj.decision || adj.outcome || "")} ${adj.ts ? "· " + esc(adj.ts) : ""}</div></div></div>`)
                            .join("")}
                        </div>
                      </div>`
                    : ""
                }
                ${
                  skepticAudits.length
                    ? `<div>
                        <strong style="font-size:12.5px">${esc(t("board.orch_recent_skeptic", { count: skepticAudits.length }))}</strong>
                        <div class="list-stack" style="margin-top:4px">
                          ${skepticAudits
                            .slice(0, 4)
                            .map((sk) => `<div class="list-row" style="cursor:default"><div><strong>${esc(sk.card_id || sk.target || sk.id || "audit")}</strong><div class="list-row-meta">${esc(sk.verdict || sk.status || "")} ${sk.summary ? "— " + esc(sk.summary) : ""}</div></div></div>`)
                            .join("")}
                        </div>
                      </div>`
                    : ""
                }
              </div>`
            : `<div style="font-size:12px;color:var(--text-muted)">${esc(t("board.orch_no_recent"))}</div>`
        }
      </div>`;
    }

    const commMeta = SNAP.community || {};
    const appsEnabled = Boolean(
      isLeader &&
      (commMeta.applications_enabled || (state.boardApplicationsData && state.boardApplicationsData.enabled && state.boardApplicationsData.is_leader))
    );
    if (appsEnabled && RUNTIME.applications_api && !state.boardApplicationsData && !state.boardApplicationsLoading && !state.boardApplicationsError) {
      fetchBoardApplications(false);
    }
    let applicationsSectionHtml = "";
    if (appsEnabled) {
      const appsPayload = state.boardApplicationsData || {};
      const appRows = Array.isArray(appsPayload.applications) ? appsPayload.applications : [];
      const pendingApps = appRows.filter((a) => String(a.status || "pending").toLowerCase() === "pending");
      const pendingBadgeCount = appRows.length ? pendingApps.length : Number(commMeta.pending_applications || 0);
      applicationsSectionHtml = `<div class="panel applications-queue-card" data-collapse-key="board:community_applications">
        <h2 class="section-heading">
          <span>${esc(t("board.applications"))}</span>
          <span class="toolbar-group">
            <span class="pill ${pendingBadgeCount > 0 ? "pill-held" : ""}">${esc(t("board.pending_count", { count: pendingBadgeCount }))}</span>
            ${RUNTIME.applications_api ? `<button type="button" class="btn btn-sm" id="refreshApplicationsBtn">↻ ${esc(t("common.refresh"))}</button>` : ""}
          </span>
        </h2>
        ${
          state.boardApplicationsLoading && !appRows.length
            ? `<div style="font-size:12.5px;color:var(--text-secondary)">${esc(t("board.apps_loading"))}</div>`
            : state.boardApplicationsError
            ? `<div style="font-size:12.5px;color:var(--danger)">${esc(state.boardApplicationsError)}</div>`
            : appRows.length
            ? `<div class="list-stack" style="max-height:280px;overflow-y:auto">
                ${appRows
                  .map((app) => {
                    const st = String(app.status || "pending").toLowerCase();
                    const warnCount = Array.isArray(app.suspicious_warnings) ? app.suspicious_warnings.length : 0;
                    return `<button type="button" class="list-row application-item" data-open-application="${esc(app.application_id)}">
                      <div style="min-width:0">
                        <div class="list-row-title">
                          <strong>@${esc(app.github_handle || "applicant")}</strong>
                          <span class="pill pill-mono">${esc(app.role_requested || "contributor")}</span>
                          <span class="pill ${st === "pending" ? "pill-held" : st === "accepted" ? "pill-ready" : "pill-danger"}">${esc(statusLabel(st))}</span>
                          ${app.ssh_pop_verified ? '<span class="pill pill-ready">SSH PoP ✓</span>' : ""}
                          ${warnCount ? `<span class="pill pill-danger">⚠ ${esc(t("board.warnings_count", { count: warnCount }))}</span>` : ""}
                        </div>
                        <div class="list-row-meta">${esc(app.hardware || t("board.no_hardware_listed"))} · ${esc(app.submitted_at || "")}</div>
                      </div>
                      <span class="pill">${esc(t("board.inspect_arrow"))}</span>
                    </button>`;
                  })
                  .join("")}
              </div>`
            : `<div class="empty-state">${esc(t("board.no_applications"))}</div>`
        }
      </div>`;
    }

    el.innerHTML = `
      ${renderPauseBannerHtml(control)}
      ${controlBarHtml}

      <div class="kpi-grid" style="grid-template-columns:repeat(auto-fit,minmax(220px,1fr))">
        ${kpis
          .map(
            (k) => `<div class="kpi-card" style="cursor:default">
              <div class="kpi-label">${esc(k.label)}</div>
              <div class="kpi-value" style="${k.color ? "color:" + k.color : ""}">${esc(k.val)}</div>
              <div class="kpi-sub">${esc(k.sub)}</div>
            </div>`
          )
          .join("")}
      </div>

      ${sentinelsSectionHtml}
      ${orchestratorSectionHtml}
      ${humanRosterPanelHtml}

      <div class="panel" style="margin-bottom:16px">
        <h2 class="section-heading">
          <span>${esc(t("board.active_sessions_roster"))}</span>
          <span class="pill ${filteredPres.length ? "pill-claimed" : completed.length ? "pill-ready" : ""}">
            ${filteredPres.length ? esc(t("board.active_count", { count: filteredPres.length })) : completed.length ? `✓ ${esc(t("board.all_sessions_finished_badge"))}` : esc(t("board.active_count", { count: 0 }))}
          </span>
        </h2>
        <div class="board-table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>${esc(t("board.col_agent"))}</th>
                <th>${esc(t("trust.col_role"))}</th>
                <th>${esc(t("board.col_tool"))}</th>
                <th>${esc(t("board.col_user_host"))}</th>
                <th>${esc(t("common.card"))}</th>
                <th>${esc(t("board.col_owned_paths"))}</th>
                <th>${esc(t("board.col_worktree"))}</th>
                <th>${esc(t("trust.col_last_seen"))}</th>
              </tr>
            </thead>
            <tbody>${rosterRows}</tbody>
          </table>
        </div>
      </div>

      ${completedSectionHtml}
      <div id="boardWorktreeHost" class="wt-health-panel"></div>

      <div class="board-section-grid">
        <div class="panel">
          <h2 class="section-heading">
            <span>${
              viewingSearch
                ? esc(t("board.search_results_heading", { query: state.boardSearchQuery }))
                : viewingArchive
                ? esc(t("board.archived_board_heading", { id: state.boardArchiveSelected }))
                : esc(t("board.main_stream"))
            }</span>
            <span class="toolbar-group">
              <label class="checkbox-label" title="${esc(t("board.agent_only_title"))}">
                <input type="checkbox" id="boardAgentOnlyChk" ${state.boardAgentOnly ? "checked" : ""}> ${esc(t("board.agent_only"))}
              </label>
              <span class="pill">${esc(t("board.shown_of_total", { shown: filteredMsgs.length, total: channelMsgs.length }))}</span>
            </span>
          </h2>
          <div id="boardRoomChannelsHost" class="room-channels-bar" role="toolbar" aria-label="${esc(t("board.room_channels_aria"))}"></div>
          ${
            RUNTIME.board_search_api || archiveSelectHtml
              ? `<div class="board-stream-controls">
                  ${
                    RUNTIME.board_search_api
                      ? `<input id="boardStreamSearch" type="search" value="${esc(state.boardSearchQuery || "")}" placeholder="${esc(t("board.stream_search_placeholder"))}">
                         <button type="button" id="boardStreamSearchBtn" class="btn btn-sm">${esc(t("common.search"))}</button>
                         ${viewingSearch ? `<button type="button" id="boardStreamSearchClear" class="btn btn-sm">${esc(t("common.clear"))}</button>` : ""}`
                      : ""
                  }
                  ${archiveSelectHtml}
                </div>`
              : ""
          }
          <div class="chip-bar" style="margin-top:0">
            ${filterDefs
              .map((f) => {
                const cnt = channelMsgs.filter(f.match).length;
                const active = f.key === activeFilter.key;
                return `<button type="button" class="filter-chip" data-board-kind="${esc(f.key)}" aria-pressed="${active ? "true" : "false"}">${esc(f.label)} <span class="tab-count">${cnt}</span></button>`;
              })
              .join("")}
          </div>
          <div class="board-msg-list">${msgCards}</div>
          ${foldFooterHtml}
        </div>

        <div class="board-human-rail">
          ${humanAttentionHtml}
          ${applicationsSectionHtml}
          ${moderationHtml}
          ${composeHtml}
          ${
            filteredRes.length
              ? `<div class="panel" style="border-color:color-mix(in srgb, var(--purple) 45%, var(--border))">
                  <h2 class="section-heading">
                    <span>${esc(t("board.kpi_active_reservations"))}</span>
                    <span class="pill pill-prio">${esc(t("board.active_count", { count: filteredRes.length }))}</span>
                  </h2>
                  <div class="board-res-list">${resCards}</div>
                </div>`
              : ""
          }
        </div>
      </div>
    `;

    // Restore focus & selection if user was actively typing when live auto-refresh updated the board
    if (wasMsgFocused) {
      const nextMsgEl = el.querySelector("#boardComposeMsg");
      if (nextMsgEl) {
        nextMsgEl.focus();
        if (typeof prevSelStart === "number" && typeof prevSelEnd === "number") {
          try {
            nextMsgEl.setSelectionRange(prevSelStart, prevSelEnd);
          } catch (e) {}
        }
      }
    }

    const govBtn = el.querySelector("#openGovernanceModalBtn");
    if (govBtn) govBtn.addEventListener("click", () => openGovernanceModal());
    el.querySelectorAll("[data-open-trust-governance]").forEach((btn) => {
      btn.addEventListener("click", () => openGovernanceModal());
    });
    const teamInvBtn = el.querySelector("#openTeamInvitesBtn");
    if (teamInvBtn) teamInvBtn.addEventListener("click", () => openGovernanceModal());
    const teamManageBtn = el.querySelector("#openTeamRosterManageBtn");
    if (teamManageBtn) teamManageBtn.addEventListener("click", () => openGovernanceModal());

    el.querySelectorAll("[data-board-dm-human]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const targetHandle = String(btn.dataset.boardDmHuman || "").trim();
        if (!targetHandle) return;
        state.boardComposeTo = `@${targetHandle}`;
        state.boardReplyTo = "";
        state.boardThreadId = "";
        state.boardReplyEpic = "";
        if (activeRoomChannel === "all") {
          state.roomChannel = "all";
        }
        const liveDmRoom = String(state.roomChannel || "all").trim() || "all";
        const dmRoomHost = el.querySelector("#boardRoomChannelsHost");
        if (dmRoomHost) {
          renderFactoryRoomChannelsDom(dmRoomHost, roomChannelState, liveDmRoom);
        }
        const dmRoomNote = el.querySelector("#boardRoomChannelNote");
        if (dmRoomNote) {
          const dmEffEpic = liveDmRoom !== "all" ? liveDmRoom : "";
          if (dmEffEpic) {
            dmRoomNote.textContent = t("board.room_to_epic_hint", { epic: dmEffEpic });
            dmRoomNote.style.display = "";
          } else {
            dmRoomNote.textContent = "";
            dmRoomNote.style.display = "none";
          }
        }
        const toInput = el.querySelector("#boardComposeTo");
        const replyInput = el.querySelector("#boardComposeReplyTo");
        const threadInput = el.querySelector("#boardComposeThreadId");
        const msgInput = el.querySelector("#boardComposeMsg");
        const form = el.querySelector("#boardTabPostForm");
        if (toInput) toInput.value = `@${targetHandle}`;
        if (replyInput) replyInput.value = "";
        if (threadInput) threadInput.value = "";
        if (form) form.scrollIntoView({ behavior: "smooth", block: "center" });
        if (msgInput) msgInput.focus();
        showToast(t("board.composing_dm", { handle: targetHandle }), "ok");
      });
    });

    const bArChk = el.querySelector("#boardAutoRefreshChk");
    if (bArChk) {
      bArChk.addEventListener("change", () => setAutoRefresh(bArChk.checked));
    }
    const agentOnlyChk = el.querySelector("#boardAgentOnlyChk");
    if (agentOnlyChk) {
      agentOnlyChk.addEventListener("change", () => {
        state.boardAgentOnly = agentOnlyChk.checked;
        renderBoard();
      });
    }

    const toggleAttBtn = el.querySelector("#toggleHumanAttBtn");
    if (toggleAttBtn) {
      toggleAttBtn.addEventListener("click", () => {
        const currentlyCollapsed = state.humanAttentionCollapsed === null ? unreadHumanCount === 0 : state.humanAttentionCollapsed;
        state.humanAttentionCollapsed = !currentlyCollapsed;
        renderBoard();
      });
    }

    const ackAllBtn = el.querySelector("#ackAllHumanAttBtn");
    if (ackAllBtn) {
      ackAllBtn.addEventListener("click", async () => {
        await markHumanAttentionRead([], { all: true });
      });
    }
    const boardWtHost = el.querySelector("#boardWorktreeHost");
    if (boardWtHost) {
      mountWorktreeHealthSection(boardWtHost, { defaultOpen: false });
    }

    el.querySelectorAll("[data-ack-human-id]").forEach((btn) => {
      btn.addEventListener("click", async (ev) => {
        ev.stopPropagation();
        await markHumanAttentionRead(btn.dataset.ackHumanId);
      });
    });

    const refSentinelsBtn = el.querySelector("#refreshSentinelsBtn");
    if (refSentinelsBtn && RUNTIME.sentinels_api) {
      refSentinelsBtn.addEventListener("click", async () => {
        try {
          const res = await fetch(RUNTIME.sentinels_api, { cache: "no-store" });
          const data = await res.json();
          if (res.ok && Array.isArray(data.sentinels)) {
            SNAP.sentinels = data.sentinels;
            renderBoard();
            showToast(t("board.sentinels_refreshed"), "ok");
          }
        } catch (err) {
          showToast(t("board.sentinels_refresh_failed"), "error");
        }
      });
    }

    const postSentinelAction = async (payload, okMsg) => {
      try {
        const { res, data } = await apiPostJson(RUNTIME.sentinels_api, payload);
        if (!res.ok) {
          showToast(data.message || data.error || t("board.sentinel_update_failed"), "error");
          return;
        }
        if (Array.isArray(data.sentinels)) {
          SNAP.sentinels = data.sentinels;
        } else {
          await refreshSnapshot(true);
        }
        renderBoard();
        showToast(okMsg, "ok");
      } catch (err) {
        showToast(t("board.sentinels_unreachable"), "error");
      }
    };

    el.querySelectorAll("[data-sentinel-set-ready]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const slug = btn.dataset.sentinelSetReady;
        postSentinelAction(
          { action: "set", slug, status: "READY", ci_verified_green: true, by_agent: getLocalHandle() },
          t("board.sentinel_marked_ready", { slug })
        );
      });
    });

    el.querySelectorAll("[data-sentinel-set-blocked]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const slug = btn.dataset.sentinelSetBlocked;
        const reason = window.prompt(t("board.sentinel_blocked_prompt", { slug }), t("board.sentinel_blocked_default"));
        if (reason === null) return;
        const cleanReason = reason.trim() || t("board.sentinel_blocked_default");
        postSentinelAction(
          { action: "set", slug, status: "BLOCKED", error_summary: cleanReason, by_agent: getLocalHandle() },
          t("board.sentinel_marked_blocked", { slug })
        );
      });
    });

    el.querySelectorAll("[data-sentinel-clear]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const slug = btn.dataset.sentinelClear;
        postSentinelAction({ action: "clear", slug }, t("board.sentinel_cleared", { slug }));
      });
    });

    const refOrchBtn = el.querySelector("#refreshOrchestratorBtn");
    if (refOrchBtn && RUNTIME.orchestrator_api) {
      refOrchBtn.addEventListener("click", async () => {
        try {
          const res = await fetch(RUNTIME.orchestrator_api, { cache: "no-store" });
          const data = await res.json();
          if (res.ok && data.orchestrator) {
            SNAP.orchestrator = data.orchestrator;
            renderBoard();
            showToast(t("board.orch_refreshed"), "ok");
          }
        } catch (err) {
          showToast(t("board.orch_refresh_failed"), "error");
        }
      });
    }

    const refAppsBtn = el.querySelector("#refreshApplicationsBtn");
    if (refAppsBtn) {
      refAppsBtn.addEventListener("click", () => fetchBoardApplications(true));
    }

    el.querySelectorAll("[data-open-application]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const appId = btn.dataset.openApplication;
        const appRows = (state.boardApplicationsData && Array.isArray(state.boardApplicationsData.applications)) ? state.boardApplicationsData.applications : [];
        const app = appRows.find((a) => a.application_id === appId);
        if (app) openApplicationInspector(app);
      });
    });

    // Moderation queue actions
    el.querySelectorAll("[data-mod-approve]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          const { res, data } = await apiPostJson(RUNTIME.board_moderate_api, {
            action: "approve",
            item_id: btn.dataset.modApprove,
            by: getLocalHandle(),
          });
          if (!res.ok) {
            showToast(data.message || t("board.mod_approve_failed"), "error");
            return;
          }
          if (data.board) SNAP.board = data.board;
          rebuildSnapIndex(SNAP);
          updateHeader();
          renderBoard();
          showToast(t("board.mod_approved_toast"), "ok");
        } catch (err) {
          showToast(t("board.mod_unreachable"), "error");
        }
      });
    });
    el.querySelectorAll("[data-mod-start-edit]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const id = btn.dataset.modStartEdit;
        const found = modQueueAll.find((m) => m.id === id);
        state.editingModItemId = id;
        state.editingModText = found ? found.message : "";
        renderBoard();
      });
    });
    el.querySelectorAll("[data-mod-cancel-edit]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.editingModItemId = null;
        state.editingModText = "";
        renderBoard();
      });
    });
    el.querySelectorAll("[data-mod-save-edit]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const id = btn.dataset.modSaveEdit;
        const ta = document.getElementById(`modEditInput-${id}`);
        const msg = ta ? ta.value.trim() : state.editingModText;
        if (!msg) return;
        try {
          const { res, data } = await apiPostJson(RUNTIME.board_moderate_api, {
            action: "edit_approve",
            item_id: id,
            message: msg,
            by: getLocalHandle(),
          });
          if (!res.ok) {
            showToast(data.message || t("board.mod_edit_approve_failed"), "error");
            return;
          }
          state.editingModItemId = null;
          state.editingModText = "";
          if (data.board) SNAP.board = data.board;
          rebuildSnapIndex(SNAP);
          updateHeader();
          renderBoard();
          showToast(t("board.mod_edited_approved_toast"), "ok");
        } catch (err) {
          showToast(t("board.mod_unreachable"), "error");
        }
      });
    });
    el.querySelectorAll("[data-mod-reject]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const reason = window.prompt(t("board.mod_reject_prompt")) || "";
        try {
          const { res, data } = await apiPostJson(RUNTIME.board_moderate_api, {
            action: "reject",
            item_id: btn.dataset.modReject,
            reason,
            by: getLocalHandle(),
          });
          if (!res.ok) {
            showToast(data.message || t("board.mod_reject_failed"), "error");
            return;
          }
          if (data.board) SNAP.board = data.board;
          rebuildSnapIndex(SNAP);
          updateHeader();
          renderBoard();
          showToast(t("board.mod_rejected_toast"), "warn");
        } catch (err) {
          showToast(t("board.mod_unreachable"), "error");
        }
      });
    });

    const pauseBtn = el.querySelector("[data-open-board-pause]");
    if (pauseBtn) pauseBtn.addEventListener("click", () => openBoardPauseModal());
    el.querySelectorAll("[data-open-board-resume]").forEach((btn) => {
      btn.addEventListener("click", () => openBoardResumeModal());
    });
    const arcBtn = el.querySelector("[data-open-board-archive]");
    if (arcBtn) arcBtn.addEventListener("click", () => openBoardArchiveModal());

    const arcSel = el.querySelector("#boardArchiveSelect");
    if (arcSel && RUNTIME.board_archive_read_api) {
      arcSel.addEventListener("change", async () => {
        const chosen = arcSel.value;
        state.boardArchiveSelected = chosen;
        state.boardSearchQuery = "";
        state.boardSearchHits = null;
        if (!chosen) {
          state.boardArchiveData = null;
          renderBoard();
          return;
        }
        try {
          const res = await fetch(`${RUNTIME.board_archive_read_api}?id=${encodeURIComponent(chosen)}&limit=150`, { cache: "no-store" });
          const data = await res.json();
          if (!res.ok) {
            showToast(data.message || t("board.archive_load_failed"), "error");
            state.boardArchiveSelected = "";
            state.boardArchiveData = null;
          } else {
            state.boardArchiveData = data;
          }
        } catch (err) {
          showToast(t("board.archive_unreachable"), "error");
        }
        renderBoard();
      });
    }

    const searchIn = el.querySelector("#boardStreamSearch");
    const searchBtn = el.querySelector("#boardStreamSearchBtn");
    const runBoardSearch = async () => {
      const qTxt = searchIn ? searchIn.value.trim() : "";
      state.boardSearchQuery = qTxt;
      if (!qTxt) {
        state.boardSearchHits = null;
        renderBoard();
        return;
      }
      try {
        const res = await fetch(`${RUNTIME.board_search_api}?q=${encodeURIComponent(qTxt)}&include_archive=1&limit=50`, { cache: "no-store" });
        const data = await res.json();
        state.boardSearchHits = Array.isArray(data.hits) ? data.hits : [];
      } catch (err) {
        showToast(t("board.search_failed"), "error");
        state.boardSearchHits = [];
      }
      renderBoard();
    };
    if (searchBtn) searchBtn.addEventListener("click", runBoardSearch);
    if (searchIn) {
      searchIn.addEventListener("keydown", (ev) => {
        if (ev.key === "Enter") {
          ev.preventDefault();
          runBoardSearch();
        }
      });
    }
    const clearSearchBtn = el.querySelector("#boardStreamSearchClear");
    if (clearSearchBtn) {
      clearSearchBtn.addEventListener("click", () => {
        state.boardSearchQuery = "";
        state.boardSearchHits = null;
        renderBoard();
      });
    }

    el.querySelectorAll("[data-board-kind]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.boardKindFilter = btn.dataset.boardKind;
        renderBoard();
      });
    });

    const roomHost = el.querySelector("#boardRoomChannelsHost");
    if (roomHost) {
      renderFactoryRoomChannelsDom(roomHost, roomChannelState, activeRoomChannel);
    }
    el.querySelectorAll("[data-room-msg-idx]").forEach((bodyEl) => {
      const mid = bodyEl.getAttribute("data-room-msg-idx") || "";
      const msgObj = filteredMsgs.find((x) => String(x && x.id) === mid) || byMsgId.get(mid);
      if (msgObj) {
        renderRoomMessageBodyDom(bodyEl, String(msgObj.message || ""), String(msgObj.epic || activeRoomChannel || ""));
      }
    });
    el.querySelectorAll("[data-room-mention]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const mention = String(btn.getAttribute("data-room-mention") || "@all").trim() || "@all";
        state.boardComposeTo = mention;
        const toIn = el.querySelector("#boardComposeTo");
        const msgIn = el.querySelector("#boardComposeMsg");
        if (toIn) toIn.value = mention;
        if (msgIn) msgIn.focus();
      });
    });

    el.querySelectorAll("[data-board-reply-id]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.boardReplyTo = btn.dataset.boardReplyId || "";
        state.boardComposeTo = btn.dataset.boardReplyTo || "@all";
        state.boardThreadId = btn.dataset.boardThreadId || state.boardReplyTo || "";
        const replyEpic = String(btn.getAttribute("data-board-reply-epic") || "").trim();
        const curRoomChannel = String(state.roomChannel || "all").trim() || "all";
        const prevReplyEpic = String(state.boardReplyEpic || "").trim();
        let nextRoom = curRoomChannel;
        if (activeRoomChannel === "all") {
          nextRoom = (replyEpic && roomChannelState.validIds.has(replyEpic)) ? replyEpic : "all";
          state.roomChannel = nextRoom;
          state.boardReplyEpic = replyEpic;
        }
        const liveRoom = String(state.roomChannel || "all").trim() || "all";
        const effectiveEpic = liveRoom !== "all" ? liveRoom : String(state.boardReplyEpic || "").trim();
        if (nextRoom !== curRoomChannel || replyEpic !== prevReplyEpic) {
          if (roomHost) {
            renderFactoryRoomChannelsDom(roomHost, roomChannelState, liveRoom);
          }
          const roomNoteEl = el.querySelector("#boardRoomChannelNote");
          if (roomNoteEl) {
            if (effectiveEpic) {
              roomNoteEl.textContent = t("board.room_to_epic_hint", { epic: effectiveEpic });
              roomNoteEl.style.display = "";
            } else {
              roomNoteEl.textContent = "";
              roomNoteEl.style.display = "none";
            }
          }
        }
        const replyIn = el.querySelector("#boardComposeReplyTo");
        const threadIn = el.querySelector("#boardComposeThreadId");
        const toIn = el.querySelector("#boardComposeTo");
        const kindSel = el.querySelector("#boardComposeKind");
        const msgIn = el.querySelector("#boardComposeMsg");
        if (replyIn) replyIn.value = state.boardReplyTo;
        if (threadIn) threadIn.value = state.boardThreadId;
        if (toIn) toIn.value = state.boardComposeTo;
        if (kindSel && kindSel.value === "note") {
          kindSel.value = "answer";
          state.boardComposeKind = "answer";
        }
        if (msgIn) msgIn.focus();
      });
    });

    const postForm = el.querySelector("#boardTabPostForm");
    if (postForm && RUNTIME.board_post_api) {
      postForm.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        const fd = new FormData(postForm);
        const text = String(fd.get("message") || "").trim();
        if (!text) return;
        const toVal = String(fd.get("to") || "@all").trim() || "@all";
        const kindVal = String(fd.get("kind") || "note").trim() || "note";
        const replyVal = String(fd.get("reply_to") || "").trim();
        const threadVal = String(fd.get("thread_id") || "").trim();
        const postBody = {
          from_agent: ident.handle,
          uid: ident.uid,
          to: toVal,
          kind: kindVal,
          reply_to: replyVal || null,
          thread_id: threadVal || null,
          sender_type: ident.role === "leader" ? "human_owner" : "human_collaborator",
          message: text,
        };
        const liveRoomChannel = String(state.roomChannel || "all").trim() || "all";
        const targetEpic = liveRoomChannel !== "all"
          ? liveRoomChannel
          : String(state.boardReplyEpic || "").trim();
        if (targetEpic) {
          postBody.epic = targetEpic;
          if (toVal === "@all") {
            postBody.to_epic = targetEpic;
            postBody.allow_offline = true;
          }
        }
        try {
          const { res, data } = await apiPostJson(RUNTIME.board_post_api, postBody);
          if (!res.ok) {
            showToast(data.message || data.error || t("board.post_failed"), "error");
            return;
          }
          if (data.board) {
            SNAP.board = data.board;
            rebuildSnapIndex(SNAP);
          }
          state.boardReplyTo = "";
          state.boardThreadId = "";
          state.boardReplyEpic = "";
          state.boardComposeTo = "@all";
          state.boardComposeKind = "note";
          state.boardDraftMessage = "";
          updateHeader();
          renderBoard();
          const modState = data.entry && data.entry.approval_state === "pending_moderation";
          showToast(modState ? t("board.queued_moderation") : t("board.posted_toast", { kind: kindVal, to: toVal }), "ok");
        } catch (err) {
          showToast(t("board.endpoint_unreachable"), "error");
        }
      });
    }
    applyCollapsiblePanes(el);
  }

  // --- Tab 1: Overview ---
  function buildActiveEpicsProgressModel(snap, opts) {
    const o = opts && typeof opts === "object" ? opts : {};
    const s = snap || (typeof SNAP !== "undefined" ? SNAP : {}) || {};
    const wt = o.worktreesData || (typeof state !== "undefined" && state ? state.worktreesData : null);
    const allEpics = Array.isArray(s.epics) ? s.epics : [];
    const allItems = Array.isArray(s.items) ? s.items : [];
    const cards = allItems.filter((it) => it && it.item_kind === "card");
    const cardsByEpic = new Map();
    cards.forEach((c) => {
      const eid = String(c.epic_id || "").trim();
      if (!eid) return;
      if (!cardsByEpic.has(eid)) cardsByEpic.set(eid, []);
      cardsByEpic.get(eid).push(c);
    });
    const swarmCtx = collectLiveSwarmContext(s, wt, { nodes: cards, epics: allEpics, nowMs: o.nowMs });
    const rows = [];

    allEpics.forEach((ep) => {
      if (!ep || !ep.id) return;
      const epCards = cardsByEpic.get(ep.id) || [];
      if (isStandingLedgerEpic(ep.id, epCards, ep)) return;
      const health = String(ep.health || ep.status || "").toLowerCase();
      if (health === "complete" || health === "superseded" || health === "deferred") return;

      const openCards = epCards.filter((c) => {
        const st = String(c.status || "todo").toLowerCase();
        return !["done", "moved", "dropped", "deferred"].includes(st);
      });
      if (!openCards.length) return;

      const st = ep.status_summary || {};
      const total = epCards.length || Number(st.total || ep.cards_count || 0);
      const done = epCards.length
        ? epCards.filter((c) => ["done", "moved"].includes(String(c.status || "").toLowerCase())).length
        : (Number(st.done || 0) + Number(st.moved || 0));
      if (total > 0 && done >= total) return;
      const pct = total ? Math.round((done / total) * 100) : 0;

      const isLiveSwarm = swarmCtx.liveSwarmEpics.has(ep.id);
      let activelyClaimedCount = 0;
      const enrichedOpen = openCards.map((c) => {
        const isLiveAgent = isCardActivelyExecutingByAgent(c, { snapshot: s, worktreesData: wt, nowMs: o.nowMs });
        if (isLiveAgent) activelyClaimedCount += 1;
        const isPaused = Boolean(
          c.hold === true ||
          String(c.hold || "").toLowerCase() === "true" ||
          String(c.awaiting || "").trim() ||
          String(c.effective_status || "").toLowerCase() === "held"
        );
        const rawStatus = String(c.status || "todo").toLowerCase();
        const effStatus = String(c.effective_status || rawStatus).toLowerCase();
        let displayBucket = "queued";
        if (isLiveAgent) displayBucket = "claimed";
        else if (isPaused) displayBucket = "held";
        else if (rawStatus === "blocked" || effStatus === "blocked") displayBucket = "blocked";
        else if (effStatus === "ready" || rawStatus === "ready") displayBucket = "ready";
        else if (rawStatus === "in_progress") displayBucket = "in_progress";
        return {
          ...c,
          _isLiveAgent: isLiveAgent,
          _isPaused: isPaused,
          _displayBucket: displayBucket,
          _activeHandle: isLiveAgent ? String(c.claimed_by || c.agent || "").trim() : "",
        };
      });

      const bucketOrder = { claimed: 0, ready: 1, in_progress: 2, held: 3, blocked: 4, queued: 5 };
      enrichedOpen.sort((a, b) => {
        const ba = bucketOrder[a._displayBucket] != null ? bucketOrder[a._displayBucket] : 9;
        const bb = bucketOrder[b._displayBucket] != null ? bucketOrder[b._displayBucket] : 9;
        if (ba !== bb) return ba - bb;
        const pa = a.priority != null && Number.isFinite(Number(a.priority)) ? Number(a.priority) : 9999;
        const pb = b.priority != null && Number.isFinite(Number(b.priority)) ? Number(b.priority) : 9999;
        if (pa !== pb) return pa - pb;
        return naturalCmp(a.id, b.id);
      });

      let updatedMs = Math.max(
        parseRecencyEpochMs(ep.updated_at),
        parseRecencyEpochMs(ep.last_checkpoint)
      );
      epCards.forEach((c) => {
        updatedMs = Math.max(
          updatedMs,
          parseRecencyEpochMs(c.execution_finished_at),
          parseRecencyEpochMs(c.execution_started_at),
          parseRecencyEpochMs(c.updated_at),
          parseRecencyEpochMs(c.claimed_at)
        );
      });

      rows.push({
        epic: ep,
        id: ep.id,
        title: String(ep.title || ep.id),
        epic_num: epicNumOf(ep),
        isLiveSwarm,
        activelyClaimedCount,
        openBugs: Number(st.open_bugs || 0),
        done,
        total,
        pct,
        remaining: enrichedOpen.length,
        openCards: enrichedOpen,
        updatedMs,
      });
    });

    rows.sort((a, b) => {
      if (a.isLiveSwarm !== b.isLiveSwarm) return b.isLiveSwarm ? 1 : -1;
      if ((a.activelyClaimedCount > 0) !== (b.activelyClaimedCount > 0)) return b.activelyClaimedCount > 0 ? 1 : -1;
      if (a.updatedMs !== b.updatedMs) return b.updatedMs - a.updatedMs;
      if (b.epic_num !== a.epic_num) return b.epic_num - a.epic_num;
      return naturalCmp(b.id, a.id);
    });

    return { epics: rows, swarmCtx };
  }

  function renderActiveEpicsProgressPanelHtml(snap, opts) {
    const o = opts && typeof opts === "object" ? opts : {};
    const s = snap || (typeof SNAP !== "undefined" ? SNAP : {}) || {};
    const expandedMap = o.expandedEpics || (typeof state !== "undefined" && state && state.expandedOverviewEpics) || {};
    const model = buildActiveEpicsProgressModel(s, o);
    const rows = model.epics;
    const swarmCtx = model.swarmCtx;
    const totalEpicsCount = (s.meta && s.meta.counts && s.meta.counts.epics) || (Array.isArray(s.epics) ? s.epics.length : 0);

    const liveStripHtml = swarmCtx.activeWorkerCount > 0
      ? `<div class="live-swarm-strip" id="overviewLiveSwarmStrip">
          <div class="live-swarm-strip-left">
            <span class="pill pill-live-swarm"><span class="pulse-dot"></span> ${esc(t("overview.live_swarm_badge"))}</span>
            <strong>${esc(t("overview.live_workers_strip", { workers: swarmCtx.activeWorkerCount }))}</strong>
          </div>
          ${hasBoardTab() ? `<button type="button" class="btn btn-sm" data-kpi-jump="board">${esc(t("overview.open_board_arrow"))}</button>` : ""}
        </div>`
      : "";

    if (!rows.length) return liveStripHtml;

    const cardsHtml = rows.map((row) => {
      const isExpanded = Boolean(expandedMap[row.id]);
      const visibleCards = isExpanded ? row.openCards : row.openCards.slice(0, 6);
      const hiddenCount = Math.max(0, row.openCards.length - 6);
      const summaryText = t("overview.epic_progress_summary", {
        done: row.done,
        total: row.total,
        pct: row.pct,
        remaining: row.remaining,
      });
      const openListHtml = visibleCards.map((c) => {
        let statusPillHtml = "";
        if (c._displayBucket === "claimed") {
          statusPillHtml = `<span class="pill pill-claimed">${esc(t("status.claimed"))}</span>${c._activeHandle ? `<span class="pill pill-mono" dir="ltr">@${esc(c._activeHandle)}</span>` : ""}`;
        } else if (c._displayBucket === "held") {
          statusPillHtml = `<span class="pill pill-held">${esc(t("card.paused_on_hold"))}</span>`;
        } else if (c._displayBucket === "blocked") {
          statusPillHtml = `<span class="pill pill-danger">${esc(t("status.blocked"))}</span>`;
        } else if (c._displayBucket === "ready") {
          statusPillHtml = `<span class="pill pill-ready">${esc(t("status.ready"))}</span>`;
        } else if (c._displayBucket === "in_progress") {
          statusPillHtml = `<span class="pill pill-mono">${esc(t("status.in_progress"))}</span>`;
        } else {
          statusPillHtml = `<span class="pill">${esc(t("overview.status_queued"))}</span>`;
        }
        return `<button type="button" class="epic-open-card-row" data-open-item="${esc(c.uid)}">
          <span class="epic-open-card-main">
            <code class="pill pill-mono" dir="ltr">${esc(c.id)}</code>
            <span class="epic-open-card-title">${esc(c.title)}</span>
          </span>
          <span class="epic-open-card-badges">${statusPillHtml}</span>
        </button>`;
      }).join("");

      const toggleBtnHtml = hiddenCount > 0
        ? `<button type="button" class="btn btn-sm btn-quiet" data-toggle-epic-cards="${esc(row.id)}" aria-expanded="${isExpanded}">${esc(isExpanded ? t("overview.show_less") : t("overview.more_cards", { count: hiddenCount }))}</button>`
        : "";

      return `<div class="epic-progress-card ${row.isLiveSwarm ? "is-live-swarm" : ""}" data-epic-progress-id="${esc(row.id)}">
        <div class="epic-progress-head">
          <div style="min-width:0;flex:1 1 auto">
            <div class="k-card-meta" style="margin-bottom:4px">
              <span class="pill pill-mono" dir="ltr">${esc(row.id)}</span>
              ${row.isLiveSwarm ? `<span class="pill pill-live-swarm"><span class="pulse-dot"></span> ${esc(t("overview.live_swarm_badge"))}</span>` : ""}
              ${row.openBugs ? `<span class="pill pill-bug">${esc(t("overview.bugs_count", { count: row.openBugs }))}</span>` : ""}
            </div>
            <div class="epic-progress-title">${esc(row.title)}</div>
          </div>
          <div style="display:flex;gap:4px;flex-shrink:0">
            <button type="button" class="btn btn-sm" data-jump-epic="${esc(row.id)}">${esc(t("overview.btn_specs"))}</button>
            <button type="button" class="btn btn-sm" data-jump-dag="${esc(row.id)}">DAG</button>
            <button type="button" class="btn btn-sm" data-jump-kanban-epic="${esc(row.id)}">${esc(t("overview.btn_board"))}</button>
          </div>
        </div>
        <div class="epic-progress-meta">
          <span>${esc(summaryText)}</span>
        </div>
        <div class="progress-bar" style="margin:0"><div class="progress-fill" style="width:${row.pct}%"></div></div>
        <div class="epic-open-cards-list">${openListHtml}</div>
        ${toggleBtnHtml ? `<div style="display:flex;justify-content:flex-start">${toggleBtnHtml}</div>` : ""}
      </div>`;
    }).join("");

    return `
      ${liveStripHtml}
      <div class="panel epic-progress-panel" id="overviewActiveEpicsPanel" data-collapse-key="overview:active_epics_progress">
        <h2 class="section-heading">
          <span>${esc(t("overview.active_epics_progress_heading"))}</span>
          <span class="toolbar-group">
            <span class="pill pill-mono">${rows.length}</span>
            <button type="button" class="btn btn-sm" data-kpi-jump="epics">${esc(t("overview.all_epics_btn", { count: totalEpicsCount }))}</button>
          </span>
        </h2>
        <div class="epic-progress-grid">${cardsHtml}</div>
      </div>
    `;
  }

  function renderOverview() {
    const el = document.getElementById("panel-overview");
    const c = (SNAP.meta && SNAP.meta.counts) || {};
    const streams = SNAP.streams || [];
    const items = SNAP.items || [];
    const q = (state.globalQuery || "").trim();
    const claimedItems = items
      .filter((i) => i.item_kind === "card" && isCardActivelyExecutingByAgent(i, { snapshot: SNAP, worktreesData: state.worktreesData }))
      .sort((a, b) => compareDates(a.updated_at, b.updated_at, "desc", { num: epicNumOf(a), key: a.id }, { num: epicNumOf(b), key: b.id }));
    const effectiveHeldCount = items.filter((i) =>
      i.item_kind === "card" &&
      !["done", "moved", "dropped", "deferred"].includes(String(i.status || "").toLowerCase()) &&
      Boolean(i.hold || (i.awaiting && String(i.awaiting).trim()) || i.effective_status === "held")
    ).length;
    const readyItems = items
      .filter((i) => i.item_kind === "card" && i.effective_status === "ready")
      .sort(compareQueueCards);
    const awaiting = (SNAP.audit && SNAP.audit.awaiting_owner) || [];
    const overdue = (SNAP.audit && SNAP.audit.overdue_ledger) || [];
    const pendingInbox = (SNAP.owner_inbox || []).filter((e) => e.status === "pending");
    const recentDecisions = (SNAP.decisions || [])
      .slice()
      .sort((a, b) => compareDates(a.sort_date || a.date, b.sort_date || b.date, "desc", a.id, b.id))
      .slice(0, 8);

    let searchResultsHtml = "";
    if (q) {
      const matchedEpics = getSortedEpics(SNAP.epics || [], "newest")
        .filter((e) => matchesQuery(`${e.id} ${e.title} ${e.scope} ${e.stream_title}`, q))
        .slice(0, 5);
      const matchedCards = items
        .filter((it) => matchesQuery(`${it.id} ${it.title} ${it.epic_id} ${it.stream_title} ${it.excerpt} ${(it.tags || []).join(" ")} ${it.org} ${it.contact}`, q))
        .sort((a, b) => compareDates(a.updated_at, b.updated_at, "desc", { num: epicNumOf(a), key: a.id }, { num: epicNumOf(b), key: b.id }))
        .slice(0, 8);
      const matchedDecs = (SNAP.decisions || [])
        .filter((d) => matchesQuery(`${d.id} ${d.title} ${d.epic_id} ${d.summary}`, q))
        .sort((a, b) => compareDates(a.sort_date || a.date, b.sort_date || b.date, "desc", a.id, b.id))
        .slice(0, 5);
      const totalHits = matchedEpics.length + matchedCards.length + matchedDecs.length;
      searchResultsHtml = `
        <div class="panel search-results-banner">
          <h2 class="section-heading">
            <span>${esc(t("overview.search_results_for", { query: q }))}</span>
            <span class="toolbar-group">
              <span class="pill">${totalHits ? esc(t("overview.top_matches_count", { count: totalHits })) : esc(t("overview.zero_matches"))}</span>
              <button type="button" class="btn btn-sm" data-kpi-jump="knowledge">${esc(t("overview.all_in_kg"))}</button>
            </span>
          </h2>
          ${
            totalHits
              ? `<div class="list-stack">
                  ${matchedEpics
                    .map(
                      (e) => `<button type="button" class="list-row" data-jump-epic="${esc(e.id)}">
                        <div>
                          <div class="list-row-title"><span class="pill pill-mono">${esc(t("common.epic"))}</span> <span class="pill pill-mono">${esc(e.id)}</span> ${esc(e.title)}</div>
                          <div class="list-row-meta">${esc(e.stream_title)} · ${esc(statusLabel(e.health))}</div>
                        </div>
                        <span class="pill">${esc(t("overview.open_epic"))}</span>
                      </button>`
                    )
                    .join("")}
                  ${matchedCards
                    .map(
                      (it) => `<button type="button" class="list-row" data-open-item="${esc(it.uid)}">
                        <div>
                          <div class="list-row-title"><span class="pill pill-mono">${esc(it.id)}</span> ${esc(it.title)}</div>
                          <div class="list-row-meta">${esc(it.epic_id || it.stream_title)} · ${esc(statusLabel(it.effective_status))}</div>
                        </div>
                        <span class="pill ${pillClass(it.effective_status)}">${esc(statusLabel(it.effective_status))}</span>
                      </button>`
                    )
                    .join("")}
                  ${matchedDecs
                    .map(
                      (d) => `<button type="button" class="list-row" data-open-decision="${esc(d.uid)}">
                        <div>
                          <div class="list-row-title"><span class="pill pill-mono">${esc(d.id)}</span> ${esc(d.title)}</div>
                          <div class="list-row-meta">${esc(d.epic_id)}${d.date ? " · " + esc(d.date) : ""}</div>
                        </div>
                        <span class="pill">${esc(t("common.decision"))}</span>
                      </button>`
                    )
                    .join("")}
                </div>`
              : `<div class="empty-state">${esc(t("overview.search_no_matches"))}</div>`
          }
        </div>`;
    }

    const openBugs = items
      .filter((i) => i.item_kind === "card" && i.is_bug && !["done", "moved", "dropped"].includes(i.status))
      .sort((a, b) => severityRank(a) - severityRank(b) || compareDates(a.updated_at, b.updated_at, "desc", { num: epicNumOf(a), key: a.id }, { num: epicNumOf(b), key: b.id }));
    const activeRadarEpics = getSortedEpics(SNAP.epics || [], "newest")
      .filter((e) => ["attention", "active"].includes(e.health) || (e.status_summary && (e.status_summary.in_progress > 0 || e.status_summary.open_bugs > 0)))
      .sort((a, b) => {
        const al = isStandingLedgerEpic(a.id, null, a) ? 1 : 0;
        const bl = isStandingLedgerEpic(b.id, null, b) ? 1 : 0;
        if (al !== bl) return al - bl;
        const ac = (a.status_summary && a.status_summary.in_progress) || 0;
        const bc = (b.status_summary && b.status_summary.in_progress) || 0;
        if (Boolean(ac) !== Boolean(bc)) return bc ? 1 : -1;
        const ab = (a.status_summary && a.status_summary.open_bugs) || 0;
        const bb = (b.status_summary && b.status_summary.open_bugs) || 0;
        const aa = a.health === "attention" || ab > 0 ? 0 : 1;
        const ba = b.health === "attention" || bb > 0 ? 0 : 1;
        if (aa !== ba) return aa - ba;
        if (Boolean(ab) !== Boolean(bb)) return bb ? 1 : -1;
        return compareDates(a.updated_at, b.updated_at, "desc", { num: epicNumOf(a), key: a.id }, { num: epicNumOf(b), key: b.id });
      })
      .slice(0, 6);

    const repoTelText = formatTelemetrySummary(SNAP.telemetry);
    const alertSentinels = (Array.isArray(SNAP.sentinels) ? SNAP.sentinels : []).filter((sn) => {
      const st = String((sn && sn.status) || "").toUpperCase();
      return st === "PENDING" || st === "BLOCKED";
    });
    const blockedSentinelsCount = alertSentinels.filter((sn) => String(sn.status || "").toUpperCase() === "BLOCKED").length;
    const overviewSentinelPillHtml = alertSentinels.length
      ? `<button type="button" class="overview-sentinel-alert ${blockedSentinelsCount > 0 ? "is-blocked" : ""}" data-kpi-jump="board" title="${esc(t("overview.sentinel_pill_title"))}">
          <span>
            <span class="pill ${blockedSentinelsCount > 0 ? "pill-sentinel-blocked" : "pill-sentinel-pending"}">${blockedSentinelsCount > 0 ? esc(t("overview.sentinel_blocked")) : esc(t("overview.sentinel_pending"))}</span>
            <strong>${alertSentinels.map((s) => esc(s.slug)).join(", ")}</strong>
            ${alertSentinels[0] && (alertSentinels[0].error_summary || alertSentinels[0].notes) ? ` — ${esc(alertSentinels[0].error_summary || alertSentinels[0].notes)}` : ""}
          </span>
          <span class="pill">${esc(t("overview.open_board_arrow"))}</span>
        </button>`
      : "";

    const postUpgradeNotice = SNAP.meta && SNAP.meta.post_upgrade_notice ? SNAP.meta.post_upgrade_notice : null;
    const postUpgradePillHtml = postUpgradeNotice
      ? `<button type="button" class="overview-sentinel-alert" data-kpi-jump="audit" title="${esc(t("overview.post_upgrade_title"))}">
          <span>
            <span class="pill pill-sentinel-pending">${esc(t("overview.eos_upgraded_badge", { version: postUpgradeNotice.installed_version || "" }))}</span>
            <strong>${esc(t("overview.post_upgrade_items", { count: postUpgradeNotice.actionable_count || 0 }))}</strong>
            — <code>python3 eos/epic.py doctor</code> (${esc((postUpgradeNotice.categories || []).slice(0, 4).join(", "))})
          </span>
          <span class="pill">${esc(t("overview.open_audit_arrow"))}</span>
        </button>`
      : "";

    const kpis = [
      { label: t("overview.streams"), val: c.streams || 0, sub: t("overview.kpi_streams_sub", { epics: c.epics || 0, specs: c.specs || 0 }), jump: "epics" },
      { label: t("overview.kpi_claimed"), val: claimedItems.length, sub: t("overview.kpi_claimed_sub", { held: effectiveHeldCount || c.held || 0 }), color: claimedItems.length ? "var(--claimed)" : "", jump: "kanban-status" },
      { label: t("overview.kpi_ready_now"), val: c.ready_now || 0, sub: t("overview.kpi_blocked_sub", { blocked: c.blocked || 0 }) + (openBugs.length ? ` · ${t("overview.open_bugs_count", { count: openBugs.length })}` : ` · ${t("overview.priority_ordered")}`), color: "var(--ok)", jump: "kanban-ready" },
      { label: t("overview.kpi_completed"), val: c.done || 0, sub: t("overview.kpi_completed_sub", { total: c.cards || 0 }) + (repoTelText ? " · " + repoTelText : ""), jump: "kanban-status" },
      { label: t("overview.kpi_awaiting_inbox"), val: (c.awaiting_owner || 0) + (c.owner_inbox_pending || 0), sub: t("overview.kpi_awaiting_sub", { inbox: c.owner_inbox_pending || 0, due: c.overdue_ledger || 0 }), color: (c.awaiting_owner || c.owner_inbox_pending) ? "var(--warn)" : "", jump: "audit" },
      { label: t("tabs.knowledge"), val: c.knowledge_nodes || 0, sub: t("overview.kpi_kg_sub", { edges: c.knowledge_edges || 0, stale: c.stale_evidence || 0 }), color: c.stale_evidence ? "var(--danger)" : "", jump: "knowledge" },
    ];

    const activeEpicsProgressHtml = renderActiveEpicsProgressPanelHtml(SNAP, {
      worktreesData: state.worktreesData,
      expandedEpics: state.expandedOverviewEpics,
    });

    el.innerHTML = `
      ${renderPauseBannerHtml((SNAP.board && SNAP.board.control) || null)}
      ${searchResultsHtml}
      <div class="kpi-grid">
        ${kpis
          .map(
            (k) => `<button type="button" class="kpi-card" data-kpi-jump="${esc(k.jump)}">
          <div class="kpi-label">${esc(k.label)}</div>
          <div class="kpi-value" style="${k.color ? "color:" + k.color : ""}">${esc(k.val)}</div>
          <div class="kpi-sub">${esc(k.sub)}</div>
        </button>`
          )
          .join("")}
      </div>
      ${overviewSentinelPillHtml}
      ${postUpgradePillHtml}
      <section id="overviewProgressMapHost"></section>
      <section id="overviewActiveEpicsHost">${activeEpicsProgressHtml}</section>
      <section id="overviewWakeTriggersHost"></section>
      <section id="overviewWorktreeHost" class="wt-health-panel"></section>

      ${
        openBugs.length
          ? `<div class="panel" style="border-color:var(--danger);margin-bottom:18px">
              <h2 class="section-heading">
                <span>${esc(t("overview.open_bugs_heading"))}</span>
                <span class="toolbar-group">
                  <span class="pill pill-bug">${esc(t("overview.open_count_badge", { count: openBugs.length }))}</span>
                  <button type="button" class="btn btn-sm" data-kpi-jump="kanban-bugs">${esc(t("overview.filter_bugs_kanban"))}</button>
                </span>
              </h2>
              <div class="list-stack">
                ${openBugs
                  .slice(0, 6)
                  .map(
                    (it) => `<button type="button" class="list-row" data-open-item="${esc(it.uid)}">
                      <div>
                        <div class="list-row-title">${bugBadgesHtml(it)} <span class="pill pill-mono">${esc(it.id)}</span> ${esc(it.title)}</div>
                        <div class="list-row-meta">${esc(it.epic_id)} · ${esc(statusLabel(it.effective_status))}${it.claimed ? " · " + esc(t("overview.claimed_by_inline", { actor: it.claimed_by })) : ""}</div>
                      </div>
                      <span class="pill ${pillClass(it.effective_status)}">${esc(statusLabel(it.effective_status))}</span>
                    </button>`
                  )
                  .join("")}
              </div>
            </div>`
          : ""
      }

      ${
        claimedItems.length
          ? `<div class="panel" style="border-color:var(--claimed);margin-bottom:18px">
              <h2 class="section-heading">
                <span><span class="pulse-dot"></span> ${esc(t("overview.actively_claimed_heading"))}</span>
                <span class="pill pill-claimed">${claimedItems.length}</span>
              </h2>
              <div class="list-stack">
                ${claimedItems
                  .slice(0, 8)
                  .map(
                    (it) => `<button type="button" class="list-row" style="border-color:color-mix(in srgb, var(--claimed) 45%, var(--border))" data-open-item="${esc(it.uid)}">
                      <div>
                        <div class="list-row-title">${bugBadgesHtml(it)} <span class="pill pill-mono">${esc(it.id)}</span> ${esc(it.title)}</div>
                        <div class="list-row-meta">${esc(it.epic_id)} · ${esc(t("overview.claimed_by_inline", { actor: it.claimed_by }))} · ${esc(t("overview.click_follow_on_hint"))}</div>
                      </div>
                      <span style="display:inline-flex;gap:6px;align-items:center;flex-wrap:wrap">
                        <span class="pill pill-claimed">${esc(t("status.claimed"))}</span>
                      </span>
                    </button>`
                  )
                  .join("")}
              </div>
            </div>`
          : ""
      }

      ${
        (() => {
          const b = SNAP.board || { active_count: 0, presence: [], messages: [], reservations: [] };
          const pres = Array.isArray(b.presence) ? b.presence : [];
          const msgs = Array.isArray(b.messages) ? b.messages : [];
          const res = Array.isArray(b.reservations) ? b.reservations : [];
          if (!pres.length && !msgs.length && !res.length) return "";
          return `<div class="panel" style="border-color:color-mix(in srgb, var(--accent) 55%, var(--border));margin-bottom:18px">
              <h2 class="section-heading">
                <span>${esc(t("overview.presence_board_heading"))}</span>
                <span class="toolbar-group">
                  <span class="pill">${esc(t("overview.presence_summary", { active: pres.length, locks: res.length, msgs: msgs.length }))}</span>
                  <button type="button" class="btn btn-sm" data-kpi-jump="board">${esc(t("overview.open_board_arrow"))}</button>
                </span>
              </h2>
              ${
                pres.length
                  ? `<div style="display:flex;flex-wrap:wrap;gap:8px;margin-bottom:${msgs.length ? "10px" : "0"}">
                      ${pres
                        .map((p) => {
                          const paths = (p.owns_paths || []).slice(0, 2).join(", ");
                          const roleTag = p.role && p.role !== "standalone" ? `[${p.role}] ` : "";
                          return `<span class="pill pill-claimed" title="${esc((p.owns_paths || []).join(", "))}">
                            <span class="pulse-dot"></span>
                            <strong>${esc(roleTag + p.agent)}</strong> (${esc(p.tool || "cli")} · ${esc(p.user || "")}@${esc(p.host || "")})${p.card ? " · " + esc(p.card) : ""}${paths ? " [" + esc(paths) + "]" : ""}
                          </span>`;
                        })
                        .join("")}
                    </div>`
                  : ""
              }
              ${
                msgs.length
                  ? `<div class="list-stack">
                      ${msgs
                        .slice(-3)
                        .reverse()
                        .map(
                          (m) => `<div class="list-row" style="cursor:default">
                            <div>
                              <div class="list-row-title"><span class="pill pill-kind-${esc(m.kind || "note")}">${esc(m.kind || "note")}</span> <span class="pill pill-mono">${esc(m.from_agent)} → ${esc(m.to)}</span> ${esc(m.message)}</div>
                              <div class="list-row-meta">${esc(m.ts)}${m.card ? " · " + esc(m.card) : ""}${m.from_host ? " · " + esc(m.from_host) : ""}${m.reply_to ? " · " + esc(t("overview.reply_tag")) : ""}</div>
                            </div>
                          </div>`
                        )
                        .join("")}
                    </div>`
                  : ""
              }
            </div>`;
        })()
      }

      ${
        (() => {
          const liveSwarmSet = collectLiveSwarmContext(SNAP, state.worktreesData).liveSwarmEpics;
          const sortedRadar = activeRadarEpics.slice().sort((a, b) => {
            const al = liveSwarmSet.has(a.id) ? 0 : 1;
            const bl = liveSwarmSet.has(b.id) ? 0 : 1;
            return al - bl;
          });
          return sortedRadar.length
            ? `<h2 class="section-heading">
              <span>${esc(t("overview.active_epics"))}</span>
              <button type="button" class="btn btn-sm" data-kpi-jump="epics">${esc(t("overview.all_epics_btn", { count: c.epics || 0 }))}</button>
            </h2>
            <div class="radar-grid">
              ${sortedRadar
                .map((e) => {
                  const st = e.status_summary || {};
                  const tot = st.total || 0;
                  const done = (st.done || 0) + (st.moved || 0);
                  const pct = tot ? Math.round((done / tot) * 100) : 0;
                  const isSwarm = liveSwarmSet.has(e.id);
                  const hasClaimed = isSwarm || (st.in_progress || 0) > 0;
                  return `<div class="radar-card ${hasClaimed ? "has-claimed" : ""}">
                    <div class="radar-card-head">
                      <span class="k-card-meta">
                        <span class="pill pill-mono" dir="ltr">${esc(e.id)}</span>
                        ${isSwarm ? `<span class="pill pill-live-swarm"><span class="pulse-dot"></span> ${esc(t("overview.live_swarm_badge"))}</span>` : (hasClaimed ? `<span class="pill pill-claimed">${esc(t("board.active_count", { count: st.in_progress }))}</span>` : `<span class="pill ${pillClass(e.health)}">${esc(statusLabel(e.health))}</span>`)}
                        ${st.open_bugs ? `<span class="pill pill-bug">${esc(t("overview.bugs_count", { count: st.open_bugs }))}</span>` : ""}
                      </span>
                      <span style="font-size:11.5px;font-weight:700;color:var(--text-secondary)">${done}/${tot} (${pct}%)</span>
                    </div>
                    <div class="radar-card-title">${esc(e.title)}</div>
                    <div class="progress-bar" style="margin-top:0"><div class="progress-fill" style="width:${pct}%"></div></div>
                    <div class="radar-card-actions">
                      <span style="font-size:11px;color:var(--text-muted)">${esc(t("overview.ready_count", { count: st.ready || 0 }))}${formatTimestamp(e.updated_at) ? " · " + esc(formatTimestamp(e.updated_at)) : ""}</span>
                      <span style="display:flex;gap:5px">
                        <button type="button" class="btn btn-sm" data-jump-epic="${esc(e.id)}">${esc(t("overview.btn_specs"))}</button>
                        <button type="button" class="btn btn-sm" data-jump-dag="${esc(e.id)}">DAG</button>
                        <button type="button" class="btn btn-sm" data-jump-kanban-epic="${esc(e.id)}">${esc(t("overview.btn_board"))}</button>
                      </span>
                    </div>
                  </div>`;
                })
                .join("")}
            </div>`
            : "";
        })()
      }

      ${
        pendingInbox.length
          ? `<div class="panel" style="border-color:var(--warn);margin-bottom:18px">
              <h2 class="section-heading">${esc(t("overview.pending_inbox_heading"))} <span class="pill pill-held">${pendingInbox.length}</span></h2>
              <div class="list-stack">
                ${pendingInbox
                  .slice(0, 8)
                  .map(
                    (e) => `<div class="list-row" data-open-owner-inbox="${esc(e.epic_id)}|${esc(e.id)}" title="${esc(t("overview.open_directive_title"))}">
                      <div>
                        <div class="list-row-title"><span class="pill pill-mono">${esc(e.id)}</span> <span class="pill">${esc(e.kind)}</span> ${esc(e.epic_id)}${e.card ? "/" + esc(e.card) : ""}</div>
                        <div class="list-row-meta">${esc(e.message)} · ${esc(e.created)}</div>
                      </div>
                      ${RUNTIME.writable ? `<button type="button" class="btn btn-sm" data-ack-inbox="${esc(e.epic_id)}|${esc(e.id)}">${esc(t("overview.ack_btn"))}</button>` : `<span class="pill pill-held">${esc(t("status.pending"))}</span>`}
                    </div>`
                  )
                  .join("")}
              </div>
            </div>`
          : ""
      }

      <h2 class="section-heading">${esc(t("overview.streams"))} (${streams.length})</h2>
      <div class="stream-grid">
        ${streams
          .map(
            (s) => `<button type="button" class="stream-tile" style="--stream-color:${esc(s.color)}" data-goto-stream="${esc(s.id)}">
          <div class="stream-tile-top">
            <span class="stream-tile-title">${esc(s.title)}</span>
            <span class="pill">${s.item_count}</span>
          </div>
          <div class="k-card-meta">
            <span class="pill pill-mono">${esc(s.category)}</span>
            ${renderPrivacyBadgeHtml(Boolean(s.private), { short: true })}
            ${s.source_missing ? `<span class="pill pill-danger">${esc(t("overview.missing_source"))}</span>` : ""}
          </div>
          ${s.description ? `<p class="stream-tile-desc">${esc(s.description)}</p>` : ""}
        </button>`
          )
          .join("")}
      </div>

      <div class="overview-columns">
        <div class="panel">
          <h2 class="section-heading">${esc(t("overview.kpi_ready_now"))} <span class="pill pill-ready">${readyItems.length}</span></h2>
          <div class="list-stack">
            ${
              readyItems.length
                ? readyItems
                    .slice(0, 10)
                    .map(
                      (it) => `<button type="button" class="list-row" data-open-item="${esc(it.uid)}">
                <div>
                  <div class="list-row-title">
                    <span class="pill pill-mono">${esc(it.id)}</span>
                    ${it.priority != null ? `<span class="pill pill-prio">P${esc(it.priority)}</span>` : ""}
                    ${esc(it.title)}
                  </div>
                  <div class="list-row-meta">${esc(it.epic_id)} · ${esc(it.stream_title)}${it.stage ? " · " + esc(it.stage) : ""}</div>
                </div>
                <span class="pill pill-ready">${esc(t("status.ready"))}</span>
              </button>`
                    )
                    .join("")
                : `<div class="empty-state">${esc(t("overview.no_ready_cards"))}</div>`
            }
          </div>
        </div>

        <div class="panel">
          <h2 class="section-heading">${esc(t("overview.awaiting_followups_heading"))} <span class="pill">${awaiting.length + overdue.length}</span></h2>
          <div class="list-stack">
            ${
              awaiting.length || overdue.length
                ? [
                    ...awaiting.slice(0, 6).map(
                      (a) => `<button type="button" class="list-row" data-open-item="${esc(a.uid)}">
                        <div>
                          <div class="list-row-title"><span class="pill pill-mono">${esc(a.id)}</span> ${esc(a.title)}</div>
                          <div class="list-row-meta">${esc(t("overview.awaiting_prefix", { who: a.awaiting }))}${a.question ? ": " + esc(a.question) : ""}</div>
                        </div>
                        <span class="pill pill-deferred">${esc(t("status.awaiting"))}</span>
                      </button>`
                    ),
                    ...overdue.slice(0, 6).map(
                      (o) => `<button type="button" class="list-row" data-open-item="${esc(o.uid)}">
                        <div>
                          <div class="list-row-title"><span class="pill pill-mono">${esc(o.id)}</span> ${esc(o.title)}</div>
                          <div class="list-row-meta">${esc(o.org || o.epic_id)} · ${esc(t("overview.due_prefix"))} ${esc(o.next_due)}</div>
                        </div>
                        <span class="pill ${o.overdue ? "pill-danger" : "pill-deferred"}">${o.overdue ? esc(t("modules.ops.kpi_overdue")) : esc(t("modules.ops.due_soon"))}</span>
                      </button>`
                    ),
                  ].join("")
                : `<div class="empty-state">${esc(t("overview.nothing_awaiting"))}</div>`
            }
          </div>
        </div>

        <div class="panel">
          <h2 class="section-heading">${esc(t("overview.recent_decisions_heading"))} <span class="pill">${(SNAP.decisions || []).length}</span></h2>
          <div class="list-stack">
            ${
              recentDecisions.length
                ? recentDecisions
                    .map(
                      (d) => `<button type="button" class="list-row" data-open-decision="${esc(d.uid)}">
                <div>
                  <div class="list-row-title"><span class="pill pill-mono">${esc(d.id)}</span> ${esc(d.title)}</div>
                  <div class="list-row-meta">${esc(d.epic_id)}${d.date ? " · " + esc(d.date) : ""}${d.standing ? " · " + esc(t("common.standing")) : ""}</div>
                </div>
              </button>`
                    )
                    .join("")
                : `<div class="empty-state">${esc(t("overview.no_decisions"))}</div>`
            }
          </div>
        </div>
      </div>
    `;
    const overviewActiveEpicsHost = document.getElementById("overviewActiveEpicsHost");
    if (overviewActiveEpicsHost) {
      overviewActiveEpicsHost.addEventListener("click", (ev) => {
        const toggleBtn = ev.target && ev.target.closest ? ev.target.closest("[data-toggle-epic-cards]") : null;
        if (!toggleBtn) return;
        const eid = toggleBtn.getAttribute("data-toggle-epic-cards");
        if (!eid) return;
        if (!state.expandedOverviewEpics) state.expandedOverviewEpics = {};
        state.expandedOverviewEpics[eid] = !state.expandedOverviewEpics[eid];
        overviewActiveEpicsHost.innerHTML = renderActiveEpicsProgressPanelHtml(SNAP, {
          worktreesData: state.worktreesData,
          expandedEpics: state.expandedOverviewEpics,
        });
        applyCollapsiblePanes(el);
      });
    }
    const progressHost = document.getElementById("overviewProgressMapHost");
    if (progressHost && _HAS_WINDOW && typeof window.__EOS_RENDER_PROGRESS_MAP__ === "function") {
      try {
        window.__EOS_RENDER_PROGRESS_MAP__(progressHost, SNAP, {
          esc,
          openItemInspector,
          setTab,
        });
      } catch (e) {}
    }
    const overviewWtHost = document.getElementById("overviewWorktreeHost");
    if (overviewWtHost) {
      mountWorktreeHealthSection(overviewWtHost, { defaultOpen: false });
    }
    const overviewWakeHost = document.getElementById("overviewWakeTriggersHost");
    if (overviewWakeHost) {
      mountWakeTriggersSection(overviewWakeHost, { compact: true });
    }
    applyCollapsiblePanes(el);
  }

  // --- Tab 2: Kanban ---
  function renderKanbanCard(it, priorityTieSet, opts) {
    const options = opts || {};
    const disablePriorityDrag = Boolean(options.disablePriorityDrag);
    const tags = (it.tags || []).slice(0, 3);
    const crmMeta = [it.org, it.contact, it.pipeline_stage, it.next_due ? `${t("overview.due_prefix")} ${it.next_due}` : ""].filter(Boolean);
    const cardClasses = ["k-card"];
    if (it.claimed) cardClasses.push("is-claimed");
    else if (it.hold) cardClasses.push("is-held");
    if (it.is_bug) cardClasses.push("is-bug");
    const isDraggableCard = RUNTIME.writable && it.item_kind === "card" && (it.claimed || ["todo", "deferred", "blocked"].includes(it.status));
    const canDrag = !disablePriorityDrag && isDraggableCard;
    const dragDisabledHint = disablePriorityDrag && RUNTIME.writable && it.item_kind === "card"
      ? t("kanban.drag_disabled_virtual")
      : "";
    const cardUid = it.uid || `${it.epic_id || ""}/${it.id || ""}`;
    const hasPriorityTie = Boolean(priorityTieSet && priorityTieSet.has(cardUid));
    const commentCount = Number(it.comment_count != null ? it.comment_count : (it.comments || []).length) || 0;
    const liveness = it.claimed ? evaluateCardClaimLiveness(it) : { stalled: false, longLock: false, reason: "" };

    const quickActions = it.item_kind === "card" && RUNTIME.writable
      ? `<div class="k-card-actions" aria-label="${esc(t("kanban.quick_actions_aria"))}">
          ${
            it.claimed
              ? `${RUNTIME.board_post_api ? `<button type="button" class="k-card-qbtn" data-card-quick-action="message_agent" data-card-uid="${esc(cardUid)}">💬 @${esc(it.claimed_by || "agent")}</button>` : ""}`
              : `${RUNTIME.card_edit_api ? `<button type="button" class="k-card-qbtn" data-card-quick-action="edit" data-card-uid="${esc(cardUid)}">✏️ ${esc(t("common.edit"))}</button>` : ""}`
          }
          ${RUNTIME.board_post_api ? `<button type="button" class="k-card-qbtn" data-card-quick-action="discuss_board" data-card-uid="${esc(cardUid)}">💬 ${esc(t("kanban.discuss_btn"))}</button>` : ""}
          ${RUNTIME.card_comment_api ? `<button type="button" class="k-card-qbtn" data-card-quick-action="comment" data-card-uid="${esc(cardUid)}">📝 ${esc(t("kanban.comment_btn"))}</button>` : ""}
          ${it.claimed && liveness.stalled && RUNTIME.card_reclaim_api ? `<button type="button" class="k-card-qbtn" style="color:var(--danger);border-color:var(--danger)" data-reclaim-card="${esc(cardUid)}">${esc(t("kanban.reclaim_btn"))}</button>` : ""}
        </div>`
      : "";

    return `<article role="button" tabindex="0" class="${cardClasses.join(" ")}"
      data-open-item="${esc(it.uid)}"
      data-card-uid="${esc(it.uid)}"
      data-card-epic="${esc(it.epic_id)}"
      data-card-id="${esc(it.id)}"
      data-card-claimed="${it.claimed ? "1" : "0"}"
      data-card-claimed-by="${esc(it.claimed_by || "")}"
      ${dragDisabledHint ? `data-drag-disabled="1" title="${esc(dragDisabledHint)}"` : ""}
      ${canDrag ? 'draggable="true"' : ""}>
      <div class="k-card-top">
        <span class="k-card-meta">
          <span class="pill pill-mono" title="${esc(it.id)}">${esc(it.id)}</span>
          ${bugBadgesHtml(it)}
          ${it.priority != null ? `<span class="pill pill-prio">P${esc(it.priority)}</span>` : ""}
          ${hasPriorityTie ? `<span class="pill pill-held" data-priority-tie="1" title="${esc(t("kanban.priority_tie_title", { epic: it.epic_id, priority: it.priority }))}">⚠ ${esc(t("kanban.tie_badge", { priority: it.priority }))}</span>` : ""}
          ${liveness.stalled ? `<span class="pill stalled-badge" title="${esc(liveness.reason)}">⚠ ${esc(liveness.longLock ? t("kanban.long_lock_badge") : t("kanban.stalled_badge"))}</span>` : ""}
        </span>
        ${
          (() => {
            const isPausedCard = Boolean(it.hold || (it.awaiting && String(it.awaiting).trim()) || it.effective_status === "held");
            const isLiveAgent = isCardActivelyExecutingByAgent(it, { snapshot: SNAP, worktreesData: state.worktreesData });
            if (isLiveAgent) {
              return `<span class="pill pill-claimed"><span class="pulse-dot"></span> ${esc(t("status.claimed"))}</span>`;
            }
            if (isPausedCard) {
              return `<span class="pill pill-held">${esc(it.hold ? t("card.paused_on_hold") : t("status.awaiting"))}</span>`;
            }
            if (it.claimed) {
              return `<span class="pill pill-mono">${esc(t("status.in_progress"))}</span>`;
            }
            return `<span class="pill ${pillClass(it.effective_status)}">${esc(statusLabel(it.effective_status))}</span>`;
          })()
        }
      </div>
      <div class="k-card-title">${esc(it.title)}</div>
      ${it.claimed ? `<div style="font-size:11.5px;color:var(--claimed);font-weight:600;margin-bottom:5px">${esc(t("kanban.locked_by_hint", { actor: it.claimed_by }))}</div>` : ""}
      ${it.excerpt ? `<p class="k-card-excerpt">${esc(it.excerpt)}</p>` : ""}
      <div class="k-card-meta">
        ${it.epic_id ? `<span class="pill pill-mono" title="${esc(it.epic_id)}">${esc(it.epic_id)}</span>` : ""}
        ${it.hold ? `<span class="pill pill-held">${esc(t("card.paused_on_hold"))}</span>` : ""}
        ${renderCardWakeChipHtml(it)}
        ${it.stale_evidence ? `<span class="pill pill-danger">${esc(t("kanban.stale_badge"))}</span>` : ""}
        ${it.awaiting ? `<span class="pill pill-deferred" title="${esc(t("overview.awaiting_prefix", { who: it.awaiting }))}">${esc(t("overview.awaiting_prefix", { who: it.awaiting }))}</span>` : ""}
        ${it.depends_on && it.depends_on.length ? `<span class="pill">${esc(t("kanban.deps_count", { count: it.depends_on.length }))}</span>` : ""}
        ${commentCount > 0 ? `<span class="pill" title="${esc(t("kanban.comments_count_title", { count: commentCount }))}">📝 ${commentCount}</span>` : ""}
        ${crmMeta.slice(0, 2).map((m) => `<span class="pill" title="${esc(m)}">${esc(m)}</span>`).join("")}
        ${tags.map((t) => `<span class="pill" title="#${esc(t)}">#${esc(t)}</span>`).join("")}
      </div>
      ${quickActions}
    </article>`;
  }

  function sortKanbanItems(list) {
    return (list || []).slice().sort(compareQueueCards);
  }

  function buildKanbanRecentlyAddedItems(list) {
    return (list || []).slice().sort((a, b) => {
      const aMs = parseRecencyEpochMs(a && (a.created_at || a.created || a.updated_at || a.updated));
      const bMs = parseRecencyEpochMs(b && (b.created_at || b.created || b.updated_at || b.updated));
      if (bMs !== aMs) return bMs - aMs;
      const na = epicNumOf(a);
      const nb = epicNumOf(b);
      if (nb !== na) return nb - na;
      const uA = parseRecencyEpochMs(a && (a.updated_at || a.updated || a.completed_at || a.claimed_at));
      const uB = parseRecencyEpochMs(b && (b.updated_at || b.updated || b.completed_at || b.claimed_at));
      if (uB !== uA) return uB - uA;
      return naturalCmp(b && b.id, a && a.id);
    });
  }

  function buildKanbanRecentlyAddedColumn(items, nowMs) {
    const sorted = buildKanbanRecentlyAddedItems(items);
    const refNow = typeof nowMs === "number" && Number.isFinite(nowMs) ? nowMs : Date.now();
    const cutoff7d = refNow - 7 * 86400000;
    const recent7dCount = sorted.filter((it) => {
      const ms = parseRecencyEpochMs(it && (it.created_at || it.created || it.updated_at || it.updated));
      return ms > 0 && ms >= cutoff7d;
    }).length;
    return {
      key: "virtual:recently_added",
      title: t("kanban.recently_added"),
      color: "#0ea5e9",
      isVirtual: true,
      defaultLimit: Math.min(25, Math.max(20, recent7dCount)),
      items: sorted,
    };
  }

  function bindKanbanDrag(container) {
    if (!RUNTIME.writable) return;
    const board = container.querySelector(".kanban-board");
    if (!board) return;
    let draggedUid = null;
    let draggedEpic = null;

    board.addEventListener("dragstart", (ev) => {
      const cardEl = ev.target.closest(".k-card[draggable='true']");
      if (!cardEl) return;
      if (cardEl.dataset.dragDisabled === "1" || (cardEl.closest && cardEl.closest('[data-virtual-col="1"]'))) {
        ev.preventDefault();
        showToast(t("kanban.drag_disabled_virtual"), "warn");
        return;
      }
      if (cardEl.dataset.cardClaimed === "1") {
        ev.preventDefault();
        showToast(
          t("kanban.drag_claimed_blocked", { id: cardEl.dataset.cardId, actor: cardEl.dataset.cardClaimedBy }),
          "warn"
        );
        return;
      }
      state.isDragging = true;
      draggedUid = cardEl.dataset.cardUid;
      draggedEpic = cardEl.dataset.cardEpic;
      cardEl.classList.add("is-dragging");
      if (ev.dataTransfer) {
        ev.dataTransfer.effectAllowed = "move";
        ev.dataTransfer.setData("text/plain", draggedUid);
      }
    });

    board.addEventListener("dragend", (ev) => {
      state.isDragging = false;
      const cardEl = ev.target.closest(".k-card");
      if (cardEl) cardEl.classList.remove("is-dragging");
      board.querySelectorAll(".k-card.drag-over").forEach((c) => c.classList.remove("drag-over"));
      draggedUid = null;
      draggedEpic = null;
    });

    board.addEventListener("dragover", (ev) => {
      const cardEl = ev.target.closest(".k-card");
      if (!cardEl || !draggedUid || cardEl.dataset.cardUid === draggedUid) return;
      if (cardEl.dataset.cardEpic !== draggedEpic) return;
      ev.preventDefault();
      cardEl.classList.add("drag-over");
    });

    board.addEventListener("dragleave", (ev) => {
      const cardEl = ev.target.closest(".k-card");
      if (cardEl) cardEl.classList.remove("drag-over");
    });

    board.addEventListener("drop", async (ev) => {
      state.isDragging = false;
      const cardEl = ev.target.closest(".k-card");
      if (!cardEl) return;
      ev.preventDefault();
      cardEl.classList.remove("drag-over");
      if (!draggedUid || cardEl.dataset.cardUid === draggedUid) return;
      if (cardEl.dataset.cardEpic !== draggedEpic) {
        showToast(t("kanban.drag_same_epic_only"), "warn");
        return;
      }
      const colBody = cardEl.closest(".kanban-col-body");
      if (!colBody) return;
      const epicCards = Array.from(colBody.querySelectorAll(`.k-card[data-card-epic="${CSS.escape(draggedEpic)}"]`))
        .filter((el) => el.dataset.cardClaimed !== "1");
      const ids = epicCards.map((el) => el.dataset.cardId);
      const fromId = draggedUid.split("/").pop();
      const toId = cardEl.dataset.cardId;
      const fromIdx = ids.indexOf(fromId);
      const toIdx = ids.indexOf(toId);
      if (fromIdx === -1 || toIdx === -1) return;
      ids.splice(fromIdx, 1);
      ids.splice(toIdx, 0, fromId);
      await reorderCardsRequest({
        epic_id: draggedEpic,
        dragged_card_id: fromId,
        ordered_card_ids: ids,
        expected_queue_rev: getExpectedQueueRev(draggedEpic),
      });
    });
  }

  function _kanbanColPrefsStorageKey(mode) {
    const repoKey =
      (typeof RUNTIME === "object" && RUNTIME && RUNTIME.active_repo) ||
      (typeof SNAP === "object" && SNAP && SNAP.meta && SNAP.meta.repo_id) ||
      "default";
    return `eos_kanban_col_prefs:${repoKey}:${mode || "stream"}`;
  }

  function loadKanbanColumnPrefs(mode) {
    try {
      const raw = localStorage.getItem(_kanbanColPrefsStorageKey(mode));
      if (!raw) return { order: [], hidden: [] };
      const parsed = JSON.parse(raw);
      return {
        order: Array.isArray(parsed && parsed.order) ? parsed.order.map(String) : [],
        hidden: Array.isArray(parsed && parsed.hidden) ? parsed.hidden.map(String) : [],
      };
    } catch (e) {
      return { order: [], hidden: [] };
    }
  }

  function saveKanbanColumnPrefs(mode, prefs) {
    try {
      const key = _kanbanColPrefsStorageKey(mode);
      const order = Array.isArray(prefs && prefs.order) ? prefs.order.map(String) : [];
      const hidden = Array.isArray(prefs && prefs.hidden) ? prefs.hidden.map(String) : [];
      if (!order.length && !hidden.length) {
        localStorage.removeItem(key);
      } else {
        localStorage.setItem(key, JSON.stringify({ order, hidden }));
      }
    } catch (e) {}
  }

  function applyKanbanColumnPrefs(cols, prefs) {
    const list = Array.isArray(cols) ? cols.slice() : [];
    const order = Array.isArray(prefs && prefs.order) ? prefs.order : [];
    const hiddenSet = new Set(Array.isArray(prefs && prefs.hidden) ? prefs.hidden : []);
    const pos = new Map();
    order.forEach((k, idx) => {
      if (!pos.has(k)) pos.set(k, idx);
    });
    const orderedCols = list
      .map((col, origIdx) => ({ col, origIdx }))
      .sort((a, b) => {
        const pa = pos.has(a.col.key)
          ? pos.get(a.col.key)
          : (a.col.isVirtual ? -1 : Number.MAX_SAFE_INTEGER);
        const pb = pos.has(b.col.key)
          ? pos.get(b.col.key)
          : (b.col.isVirtual ? -1 : Number.MAX_SAFE_INTEGER);
        if (pa !== pb) return pa - pb;
        return a.origIdx - b.origIdx;
      })
      .map((x) => x.col);
    const visibleCols = orderedCols.filter((c) => !hiddenSet.has(c.key));
    const hiddenCols = orderedCols.filter((c) => hiddenSet.has(c.key));
    return { orderedCols, visibleCols, hiddenCols };
  }

  function moveKanbanColumnInOrder(orderedKeys, key, delta) {
    const next = Array.isArray(orderedKeys) ? orderedKeys.slice() : [];
    const idx = next.indexOf(key);
    if (idx === -1) return next;
    const target = idx + delta;
    if (target < 0 || target >= next.length) return next;
    const [moved] = next.splice(idx, 1);
    next.splice(target, 0, moved);
    return next;
  }

  function reorderKanbanColumns(orderedKeys, fromKey, toKey) {
    const next = Array.isArray(orderedKeys) ? orderedKeys.slice() : [];
    const fromIdx = next.indexOf(fromKey);
    const toIdx = next.indexOf(toKey);
    if (fromIdx === -1 || toIdx === -1 || fromIdx === toIdx) return next;
    const [moved] = next.splice(fromIdx, 1);
    next.splice(toIdx, 0, moved);
    return next;
  }

  let _kanbanColsMenuListenersBound = false;

  function ensureKanbanColsMenuDismissal() {
    if (_kanbanColsMenuListenersBound) return;
    _kanbanColsMenuListenersBound = true;
    document.addEventListener("click", (ev) => {
      if (!state.kanbanColsMenuOpen) return;
      if (ev.target && ev.target.closest && ev.target.closest("#kColumnsWrap")) return;
      state.kanbanColsMenuOpen = false;
      const menu = document.getElementById("kColumnsMenu");
      const btn = document.getElementById("kColumnsBtn");
      if (menu) menu.hidden = true;
      if (btn) btn.setAttribute("aria-expanded", "false");
    });
    document.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape" && state.kanbanColsMenuOpen) {
        state.kanbanColsMenuOpen = false;
        const menu = document.getElementById("kColumnsMenu");
        const btn = document.getElementById("kColumnsBtn");
        if (menu) menu.hidden = true;
        if (btn) btn.setAttribute("aria-expanded", "false");
      }
    });
  }

  function bindKanbanColumnReorder(panelEl, mode, orderedKeys, hiddenSet) {
    const board = panelEl.querySelector(".kanban-board");
    if (!board) return;
    let draggedColKey = null;

    board.addEventListener("dragstart", (ev) => {
      const hdr = ev.target && ev.target.closest && ev.target.closest(".kanban-col-header[draggable='true']");
      if (!hdr) return;
      if (ev.target.closest("button")) {
        ev.preventDefault();
        return;
      }
      const colKey = hdr.dataset.kcolDrag;
      if (!colKey) return;
      draggedColKey = colKey;
      state.isDragging = true;
      const colEl = hdr.closest(".kanban-col");
      if (colEl) colEl.classList.add("is-col-dragging");
      if (ev.dataTransfer) {
        ev.dataTransfer.effectAllowed = "move";
        ev.dataTransfer.setData("text/x-eos-col", colKey);
      }
    });

    board.addEventListener("dragend", () => {
      if (!draggedColKey) return;
      draggedColKey = null;
      state.isDragging = false;
      board.querySelectorAll(".kanban-col.is-col-dragging, .kanban-col.col-drag-over").forEach((c) => {
        c.classList.remove("is-col-dragging");
        c.classList.remove("col-drag-over");
      });
    });

    board.addEventListener("dragover", (ev) => {
      if (!draggedColKey) return;
      const colEl = ev.target && ev.target.closest && ev.target.closest(".kanban-col[data-kcol-key]");
      if (!colEl || colEl.dataset.kcolKey === draggedColKey) return;
      ev.preventDefault();
      board.querySelectorAll(".kanban-col.col-drag-over").forEach((c) => {
        if (c !== colEl) c.classList.remove("col-drag-over");
      });
      colEl.classList.add("col-drag-over");
    });

    board.addEventListener("dragleave", (ev) => {
      if (!draggedColKey) return;
      const colEl = ev.target && ev.target.closest && ev.target.closest(".kanban-col[data-kcol-key]");
      if (colEl && (!ev.relatedTarget || !colEl.contains(ev.relatedTarget))) {
        colEl.classList.remove("col-drag-over");
      }
    });

    board.addEventListener("drop", (ev) => {
      if (!draggedColKey) return;
      const colEl = ev.target && ev.target.closest && ev.target.closest(".kanban-col[data-kcol-key]");
      const fromKey = draggedColKey;
      draggedColKey = null;
      state.isDragging = false;
      board.querySelectorAll(".kanban-col.is-col-dragging, .kanban-col.col-drag-over").forEach((c) => {
        c.classList.remove("is-col-dragging");
        c.classList.remove("col-drag-over");
      });
      if (!colEl) return;
      const toKey = colEl.dataset.kcolKey;
      if (!toKey || toKey === fromKey) return;
      ev.preventDefault();
      const nextOrder = reorderKanbanColumns(orderedKeys, fromKey, toKey);
      saveKanbanColumnPrefs(mode, { order: nextOrder, hidden: Array.from(hiddenSet) });
      renderKanban();
    });
  }

  function renderKanban() {
    const el = document.getElementById("panel-kanban");
    const streams = SNAP.streams || [];
    const epics = getSortedEpics(SNAP.epics || [], "newest");
    const allItems = SNAP.items || [];
    const presentKanban = pickPresentEpic(allItems, epics, { requireCards: true, snapshot: SNAP, worktreesData: state.worktreesData });
    const latestKanbanEpicId = presentKanban.epicId;
    const highestKanbanEpicId = pickLatestActiveEpicId(allItems, epics, { requireCards: true, snapshot: SNAP, worktreesData: state.worktreesData });
    const kTooltip = formatPresentEpicTooltip(presentKanban, epics);
    const showKanbanHighest = Boolean(highestKanbanEpicId && highestKanbanEpicId !== "all" && highestKanbanEpicId !== latestKanbanEpicId);
    const kQuickBtnHtml = latestKanbanEpicId && latestKanbanEpicId !== "all"
      ? (presentKanban.mode === "active"
          ? `<button type="button" class="btn btn-sm is-active-epic" id="kQuickLatest" aria-pressed="${state.kanbanEpic === latestKanbanEpicId}" title="${esc(kTooltip)}"><span class="pulse-dot active-epic-dot" aria-hidden="true"></span> ${esc(t("progress_map.active_epic"))}</button>`
          : `<button type="button" class="btn btn-sm" id="kQuickLatest" aria-pressed="${state.kanbanEpic === latestKanbanEpicId}" title="${esc(kTooltip)}">${esc(t("progress_map.recent_epic"))}</button>`)
      : "";
    const priorityTieSet = findPriorityTies(allItems);
    const allTags = Array.from(new Set(allItems.flatMap((i) => i.tags || []))).sort();

    const combinedKanbanQuery = [state.globalQuery, state.kanbanQuery].filter(Boolean).join(" ").trim();
    const baseFiltered = allItems.filter((it) => {
      if (state.kanbanStream !== "all" && it.stream_id !== state.kanbanStream) return false;
      if (state.kanbanEpic !== "all" && it.epic_id !== state.kanbanEpic) return false;
      if (state.kanbanTag !== "all" && !(it.tags || []).includes(state.kanbanTag)) return false;
      if (state.kanbanHideDone && ["done", "moved", "dropped"].includes(it.status)) return false;
      if (combinedKanbanQuery) {
        const blob = `${it.id} ${it.title} ${it.epic_id} ${it.stream_title} ${it.excerpt} ${(it.tags || []).join(" ")} ${it.org} ${it.contact} ${it.claimed_by || ""} ${it.status || ""} ${it.is_bug ? "bug " + (it.severity || "") : ""}`;
        if (!matchesQuery(blob, combinedKanbanQuery)) return false;
      }
      return true;
    });
    const kanbanHints = Array.from(
      new Set([
        ...epics.slice(0, 20).map((e) => e.id),
        ...allTags.slice(0, 25).map((t) => `#${t}`),
        ...allItems.filter((i) => i.claimed_by).map((i) => i.claimed_by),
      ])
    );

    const qfCounts = {
      all: baseFiltered.length,
      open: baseFiltered.filter((i) => !["done", "moved", "dropped"].includes(i.status)).length,
      claimed: baseFiltered.filter((i) => i.claimed).length,
      ready: baseFiltered.filter((i) => i.effective_status === "ready").length,
      bugs: baseFiltered.filter((i) => i.is_bug && !["done", "moved", "dropped"].includes(i.status)).length,
      blocked: baseFiltered.filter((i) => i.effective_status === "blocked").length,
    };

    const filtered = baseFiltered.filter((it) => {
      if (state.kanbanQuickFilter === "open") return !["done", "moved", "dropped"].includes(it.status);
      if (state.kanbanQuickFilter === "claimed") return Boolean(it.claimed);
      if (state.kanbanQuickFilter === "ready") return it.effective_status === "ready";
      if (state.kanbanQuickFilter === "bugs") return Boolean(it.is_bug) && !["done", "moved", "dropped"].includes(it.status);
      if (state.kanbanQuickFilter === "blocked") return it.effective_status === "blocked";
      return true;
    });

    const canCreateStream = Boolean(RUNTIME && RUNTIME.writable && RUNTIME.stream_create_api);
    const canDeleteStream = Boolean(RUNTIME && RUNTIME.writable && RUNTIME.stream_delete_api);

    let cols = [];
    if (state.kanbanMode === "stream") {
      const targetStreams =
        state.kanbanStream === "all" ? streams : streams.filter((s) => s.id === state.kanbanStream);
      cols = targetStreams.map((s) => ({
        key: `stream:${s.id}`,
        streamId: s.id,
        stream: s,
        deletable: isStreamDeletable(s),
        title: s.title,
        color: s.color,
        items: sortKanbanItems(filtered.filter((it) => it.stream_id === s.id)),
      }));
      if (state.kanbanStream === "all") {
        cols.unshift(buildKanbanRecentlyAddedColumn(filtered));
      }
    } else {
      const statusDefs = [
        { key: "claimed", title: t("overview.kpi_claimed"), color: "#06b6d4", defaultShow: true },
        { key: "ready", title: t("overview.kpi_ready_now"), color: "#059669", defaultShow: true },
        { key: "held", title: t("kanban.status_on_hold"), color: "#f59e0b", defaultShow: false },
        { key: "waiting_deps", title: t("kanban.status_waiting_deps"), color: "#64748b", defaultShow: false },
        { key: "blocked", title: t("status.blocked"), color: "#dc2626", defaultShow: true },
        { key: "deferred", title: t("kanban.status_deferred_ideas"), color: "#d97706", defaultShow: false },
        { key: "active", title: t("kanban.status_notes_watchlist"), color: "#7c3aed", defaultShow: false },
        { key: "done", title: t("status.done"), color: "#10b981", defaultShow: true },
        { key: "moved", title: t("kanban.status_moved_dropped"), color: "#94a3b8", defaultShow: false },
      ];
      cols = statusDefs
        .map((d) => ({
          key: `status:${d.key}`,
          title: d.title,
          color: d.color,
          defaultShow: d.defaultShow,
          items: sortKanbanItems(
            filtered.filter((it) =>
              d.key === "moved"
                ? ["moved", "dropped"].includes(it.effective_status)
                : it.effective_status === d.key
            )
          ),
        }))
        .filter((c) => c.items.length > 0 || c.defaultShow);
    }

    const colPrefs = loadKanbanColumnPrefs(state.kanbanMode);
    const { orderedCols, visibleCols, hiddenCols } = applyKanbanColumnPrefs(cols, colPrefs);
    const orderedKeys = orderedCols.map((c) => c.key);
    const hiddenSet = new Set(colPrefs.hidden);
    const hasCustomCols = colPrefs.order.length > 0 || hiddenCols.length > 0;
    const colsBtnLabel = hiddenCols.length
      ? `${t("kanban.columns_count_btn", { visible: visibleCols.length, total: orderedCols.length })} ▾`
      : t("kanban.columns_btn");

    el.innerHTML = `
      <div class="toolbar">
        <div class="toolbar-group">
          <input type="search" id="kTypeaheadInput" class="inline-typeahead" list="kanbanSearchHints" value="${esc(state.kanbanQuery || "")}" placeholder="${esc(t("kanban.typeahead_placeholder"))}" style="width:270px">
          <datalist id="kanbanSearchHints">
            ${kanbanHints.map((h) => `<option value="${esc(h)}"></option>`).join("")}
          </datalist>
          <div class="segmented" role="group" aria-label="${esc(t("kanban.grouping_aria"))}">
            <button type="button" data-kmode="stream" aria-pressed="${state.kanbanMode === "stream"}">${esc(t("kanban.by_stream"))}</button>
            <button type="button" data-kmode="status" aria-pressed="${state.kanbanMode === "status"}">${esc(t("kanban.by_status"))}</button>
          </div>
          <select id="kStreamSel" aria-label="${esc(t("kanban.filter_stream_aria"))}">
            <option value="all">${esc(t("kanban.all_streams_opt", { count: streams.length }))}</option>
            ${streams.map((s) => `<option value="${esc(s.id)}" ${state.kanbanStream === s.id ? "selected" : ""}>${esc(s.title)} (${s.item_count})</option>`).join("")}
          </select>
          <select id="kEpicSel" aria-label="${esc(t("kanban.filter_epic_aria"))}">
            <option value="all">${esc(t("kanban.all_epics_opt", { count: epics.length }))}</option>
            ${epics.map((e) => `<option value="${esc(e.id)}" ${state.kanbanEpic === e.id ? "selected" : ""}>${esc(e.id)} — ${esc(e.title.slice(0, 36))}</option>`).join("")}
          </select>
          ${kQuickBtnHtml}
          ${showKanbanHighest ? `<button type="button" class="btn btn-sm btn-quiet" id="kQuickHighest" aria-pressed="${state.kanbanEpic === highestKanbanEpicId}" title="${esc(t("progress_map.latest_title", { epic: highestKanbanEpicId }))}">${esc(t("progress_map.latest"))}</button>` : ""}
          <select id="kTagSel" aria-label="${esc(t("kanban.filter_tag_aria"))}">
            <option value="all">${esc(t("kanban.all_tags_opt"))}</option>
            ${allTags.map((t) => `<option value="${esc(t)}" ${state.kanbanTag === t ? "selected" : ""}>#${esc(t)}</option>`).join("")}
          </select>
        </div>
        <div class="toolbar-group">
          ${RUNTIME.writable ? `<span class="pill pill-writable">${esc(t("kanban.drag_hint_pill"))}</span>` : ""}
          <label class="checkbox-label">
            <input type="checkbox" id="kHideDone" ${state.kanbanHideDone ? "checked" : ""}> ${esc(t("kanban.hide_done"))}
          </label>
          <label class="checkbox-label">
            <input type="checkbox" id="kCompactChk" ${state.kanbanCompact ? "checked" : ""}> ${esc(t("kanban.compact"))}
          </label>
          <div class="k-cols-wrap" id="kColumnsWrap">
            <button type="button" class="btn btn-sm" id="kColumnsBtn" aria-expanded="${Boolean(state.kanbanColsMenuOpen)}" aria-pressed="${hasCustomCols}" title="${esc(t("kanban.cols_btn_title"))}">${esc(colsBtnLabel)}</button>
            <div class="k-cols-menu" id="kColumnsMenu" ${state.kanbanColsMenuOpen ? "" : "hidden"} role="dialog" aria-label="${esc(t("kanban.cols_menu_aria"))}">
              <div class="k-cols-menu-head">
                <span>${esc(t("kanban.cols_menu_head", { mode: state.kanbanMode === "stream" ? t("kanban.by_stream") : t("kanban.by_status") }))}</span>
              </div>
              <div class="k-cols-menu-list">
                ${orderedCols
                  .map((col, idx) => {
                    const isVisible = !hiddenSet.has(col.key);
                    const isDeletableStream =
                      state.kanbanMode === "stream" &&
                      canDeleteStream &&
                      Boolean(col.stream && isStreamDeletable(col.stream));
                    let streamGuardHtml = "";
                    if (state.kanbanMode === "stream") {
                      if (isDeletableStream) {
                        streamGuardHtml = `<button type="button" class="k-col-icon-btn k-col-delete-btn" data-stream-delete="${esc(col.stream.id)}" title="${esc(t("kanban.delete_stream_title"))}" aria-label="${esc(t("kanban.delete_stream_aria", { title: col.title }))}">${STREAM_TRASH_ICON_SVG}</button>`;
                      } else if (col.isVirtual) {
                        streamGuardHtml = `<span class="k-col-guard-hint" title="${esc(t("kanban.virtual_col_hide_hint"))}" aria-label="${esc(t("kanban.virtual_col_hide_hint"))}">🔒</span>`;
                      } else if (col.stream && !isStreamDeletable(col.stream)) {
                        streamGuardHtml = `<span class="k-col-guard-hint" title="${esc(t("kanban.default_stream_hide_hint"))}" aria-label="${esc(t("kanban.default_stream_hide_hint"))}">🔒</span>`;
                      }
                    }
                    return `<div class="k-cols-menu-row">
                      <label class="k-cols-menu-label">
                        <input type="checkbox" data-kcol-toggle="${esc(col.key)}" ${isVisible ? "checked" : ""}>
                        <span class="k-cols-swatch" style="background:${esc(col.color)}"></span>
                        <span class="k-cols-name" title="${esc(col.title)}">${esc(col.title)}</span>
                        <span class="pill">${col.items.length}</span>
                      </label>
                      <span class="k-cols-move-group">
                        ${streamGuardHtml}
                        <button type="button" class="k-col-icon-btn" data-kcol-move="${esc(col.key)}" data-kcol-dir="-1" ${idx === 0 ? "disabled" : ""} title="${esc(t("kanban.move_up_title"))}" aria-label="${esc(t("kanban.move_earlier_aria", { title: col.title }))}">↑</button>
                        <button type="button" class="k-col-icon-btn" data-kcol-move="${esc(col.key)}" data-kcol-dir="1" ${idx === orderedCols.length - 1 ? "disabled" : ""} title="${esc(t("kanban.move_down_title"))}" aria-label="${esc(t("kanban.move_later_aria", { title: col.title }))}">↓</button>
                      </span>
                    </div>`;
                  })
                  .join("")}
              </div>
              <div class="k-cols-menu-foot">
                <div class="k-cols-menu-foot-actions">
                  <button type="button" class="btn btn-sm btn-quiet" id="kColsShowAllBtn" ${hiddenCols.length === 0 ? "disabled" : ""}>${esc(t("kanban.show_all"))}</button>
                  <button type="button" class="btn btn-sm btn-quiet" id="kColsResetBtn" ${!hasCustomCols ? "disabled" : ""}>${esc(t("kanban.reset_default"))}</button>
                </div>
                ${canCreateStream ? `<button type="button" class="btn btn-sm btn-primary" id="kColsNewStreamBtn" title="${esc(t("kanban.new_stream_title"))}">${esc(t("kanban.new_stream"))}</button>` : ""}
              </div>
            </div>
          </div>
          ${canCreateStream ? `<button type="button" class="btn btn-sm btn-primary" id="kNewStreamBtn" title="${esc(t("kanban.new_stream_full_title"))}">${esc(t("kanban.new_stream"))}</button>` : ""}
          <span class="pill">${esc(t("kanban.shown_count", { count: filtered.length }))}</span>
        </div>
      </div>
      <div class="chip-bar" role="group" aria-label="${esc(t("kanban.quick_filters_aria"))}">
        <button type="button" class="filter-chip" data-kqf="all" aria-pressed="${state.kanbanQuickFilter === "all"}">${esc(t("common.all"))} (${qfCounts.all})</button>
        <button type="button" class="filter-chip" data-kqf="open" aria-pressed="${state.kanbanQuickFilter === "open"}">${esc(t("kanban.qf_open"))} (${qfCounts.open})</button>
        <button type="button" class="filter-chip" data-kqf="claimed" aria-pressed="${state.kanbanQuickFilter === "claimed"}">${esc(t("status.claimed"))} (${qfCounts.claimed})</button>
        <button type="button" class="filter-chip" data-kqf="ready" aria-pressed="${state.kanbanQuickFilter === "ready"}">${esc(t("status.ready"))} (${qfCounts.ready})</button>
        <button type="button" class="filter-chip is-bug-chip" data-kqf="bugs" aria-pressed="${state.kanbanQuickFilter === "bugs"}">${esc(t("kanban.qf_bugs"))} (${qfCounts.bugs})</button>
        <button type="button" class="filter-chip" data-kqf="blocked" aria-pressed="${state.kanbanQuickFilter === "blocked"}">${esc(t("status.blocked"))} (${qfCounts.blocked})</button>
      </div>
      ${
        hiddenCols.length
          ? `<div class="k-hidden-bar" role="region" aria-label="${esc(t("kanban.hidden_cols_aria"))}">
              <span class="k-hidden-label">${esc(t("kanban.hidden_cols_label"))}</span>
              ${hiddenCols
                .map(
                  (hc) =>
                    `<button type="button" class="filter-chip" data-kcol-unhide="${esc(hc.key)}" title="${esc(t("kanban.show_col_title", { title: hc.title }))}">+ ${esc(hc.title)} (${hc.items.length})</button>`
                )
                .join("")}
              <button type="button" class="btn btn-sm btn-quiet" id="kHiddenShowAllBtn">${esc(t("kanban.show_all"))}</button>
            </div>`
          : ""
      }
      <div class="kanban-board ${state.kanbanCompact ? "is-compact" : ""}">
        ${
          visibleCols.length
            ? visibleCols
                .map((col, vIdx) => {
                  const defaultLimit = col.defaultLimit || 80;
                  const limit = state.kanbanColLimits[col.key] || defaultLimit;
                  const visibleItems = col.items.slice(0, limit);
                  const remaining = Math.max(0, col.items.length - visibleItems.length);
                  let savedWidth = 0;
                  try {
                    const widths = JSON.parse(localStorage.getItem("eos_kanban_col_widths") || "{}");
                    const w = Number(widths[col.key]);
                    if (Number.isFinite(w) && w >= 260 && w <= 720) savedWidth = w;
                  } catch (e) {}
                  const widthAttr = savedWidth ? ` style="width:${Math.round(savedWidth)}px"` : "";
                  return `<div class="kanban-col" data-kcol-key="${esc(col.key)}" data-kcol-virtual="${col.isVirtual ? "1" : "0"}"${widthAttr}>
            <div class="kanban-col-header" draggable="true" data-kcol-drag="${esc(col.key)}" style="--col-color:${esc(col.color)}" title="${esc(t("kanban.drag_col_title"))}">
              <span class="kanban-col-title" title="${esc(col.title)}">${esc(col.title)}</span>
              <span class="pill">${col.items.length}</span>
              <span class="toolbar-group k-col-hdr-actions">
                <button type="button" class="k-col-icon-btn" data-kcol-move="${esc(col.key)}" data-kcol-dir="-1" ${vIdx === 0 ? "disabled" : ""} title="${esc(t("kanban.move_left_title"))}" aria-label="${esc(t("kanban.move_left_aria", { title: col.title }))}">←</button>
                <button type="button" class="k-col-icon-btn" data-kcol-move="${esc(col.key)}" data-kcol-dir="1" ${vIdx === visibleCols.length - 1 ? "disabled" : ""} title="${esc(t("kanban.move_right_title"))}" aria-label="${esc(t("kanban.move_right_aria", { title: col.title }))}">→</button>
                ${
                  state.kanbanMode === "stream" && canDeleteStream && col.stream && isStreamDeletable(col.stream)
                    ? `<button type="button" class="k-col-icon-btn k-col-delete-btn" data-stream-delete="${esc(col.stream.id)}" title="${esc(t("kanban.delete_stream_title"))}" aria-label="${esc(t("kanban.delete_stream_aria", { title: col.title }))}">${STREAM_TRASH_ICON_SVG}</button>`
                    : ""
                }
                <button type="button" class="k-col-icon-btn" data-kcol-hide="${esc(col.key)}" title="${esc(t("kanban.hide_col_title", { title: col.title }))}" aria-label="${esc(t("kanban.hide_col_title", { title: col.title }))}">✕</button>
              </span>
              ${state.kanbanMode === "stream" && col.stream ? `<div class="kanban-col-privacy-row">${renderPrivacyBadgeHtml(Boolean(col.stream.private), { short: true })}</div>` : ""}
            </div>
            <div class="kanban-col-body" data-virtual-col="${col.isVirtual ? "1" : "0"}">
              ${
                visibleItems.length
                  ? visibleItems.map((it) => renderKanbanCard(it, priorityTieSet, { disablePriorityDrag: Boolean(col.isVirtual) })).join("") +
                    (remaining > 0
                      ? `<button type="button" class="btn btn-sm k-col-more" data-kcol-more="${esc(col.key)}" data-kcol-default-limit="${defaultLimit}">${esc(t("kanban.show_more_remaining", { count: remaining }))}</button>`
                      : "")
                  : `<div class="empty-state">${esc(t("kanban.empty_col", { column: col.title }))}</div>`
              }
            </div>
            <div class="kanban-col-resizer" data-kcol-resize="${esc(col.key)}" title="${esc(t("kanban.resize_col_title"))}" role="separator" aria-orientation="vertical" aria-label="${esc(t("kanban.resize_col_aria", { title: col.title }))}"></div>
          </div>`;
                })
                .join("")
            : hiddenCols.length
            ? `<div class="empty-state">${esc(t("kanban.all_hidden_empty"))}</div>`
            : `<div class="empty-state">${esc(t("kanban.no_cols_match"))}</div>`
        }
      </div>
    `;

    // Drag-to-resize Kanban columns (persisted in localStorage, double-click resets to 360px default)
    el.querySelectorAll(".kanban-col-resizer[data-kcol-resize]").forEach((handle) => {
      const colKey = handle.dataset.kcolResize;
      const colEl = handle.closest(".kanban-col");
      if (!colEl || !colKey) return;
      const saveWidth = (w) => {
        try {
          const widths = JSON.parse(localStorage.getItem("eos_kanban_col_widths") || "{}");
          if (w === null) delete widths[colKey];
          else widths[colKey] = Math.round(w);
          localStorage.setItem("eos_kanban_col_widths", JSON.stringify(widths));
        } catch (e) {}
      };
      handle.addEventListener("dblclick", (ev) => {
        ev.preventDefault();
        ev.stopPropagation();
        colEl.style.width = "";
        saveWidth(null);
      });
      handle.addEventListener("pointerdown", (ev) => {
        ev.preventDefault();
        ev.stopPropagation();
        const startX = ev.clientX;
        const startW = colEl.getBoundingClientRect().width;
        colEl.classList.add("is-resizing");
        state.isDragging = true;
        if (typeof handle.setPointerCapture === "function") {
          try { handle.setPointerCapture(ev.pointerId); } catch (e) {}
        }
        const dirSign = _HAS_DOCUMENT && document.documentElement.dir === "rtl" ? -1 : 1;
        const onMove = (mv) => {
          const nextW = Math.max(260, Math.min(720, startW + (mv.clientX - startX) * dirSign));
          colEl.style.width = `${Math.round(nextW)}px`;
        };
        const onUp = (up) => {
          handle.removeEventListener("pointermove", onMove);
          handle.removeEventListener("pointerup", onUp);
          handle.removeEventListener("pointercancel", onUp);
          colEl.classList.remove("is-resizing");
          state.isDragging = false;
          const finalW = Math.max(260, Math.min(720, startW + (up.clientX - startX) * dirSign));
          saveWidth(finalW);
        };
        handle.addEventListener("pointermove", onMove);
        handle.addEventListener("pointerup", onUp);
        handle.addEventListener("pointercancel", onUp);
      });
    });

    el.querySelectorAll("[data-kmode]").forEach((b) =>
      b.addEventListener("click", () => {
        state.kanbanMode = b.dataset.kmode;
        renderKanban();
      })
    );
    document.getElementById("kStreamSel").addEventListener("change", (e) => {
      state.kanbanStream = e.target.value;
      renderKanban();
    });
    document.getElementById("kEpicSel").addEventListener("change", (e) => {
      state.kanbanEpic = e.target.value;
      renderKanban();
    });
    const kLatestBtn = document.getElementById("kQuickLatest");
    if (kLatestBtn && latestKanbanEpicId && latestKanbanEpicId !== "all") {
      kLatestBtn.addEventListener("click", () => {
        state.kanbanEpic = state.kanbanEpic === latestKanbanEpicId ? "all" : latestKanbanEpicId;
        renderKanban();
      });
    }
    const kHighestBtn = document.getElementById("kQuickHighest");
    if (kHighestBtn && showKanbanHighest) {
      kHighestBtn.addEventListener("click", () => {
        state.kanbanEpic = state.kanbanEpic === highestKanbanEpicId ? "all" : highestKanbanEpicId;
        renderKanban();
      });
    }
    document.getElementById("kTagSel").addEventListener("change", (e) => {
      state.kanbanTag = e.target.value;
      renderKanban();
    });
    document.getElementById("kHideDone").addEventListener("change", (e) => {
      state.kanbanHideDone = e.target.checked;
      renderKanban();
    });
    document.getElementById("kCompactChk").addEventListener("change", (e) => {
      state.kanbanCompact = e.target.checked;
      renderKanban();
    });
    el.querySelectorAll("[data-kqf]").forEach((btn) =>
      btn.addEventListener("click", () => {
        state.kanbanQuickFilter = btn.dataset.kqf;
        renderKanban();
      })
    );
    const kTypeahead = document.getElementById("kTypeaheadInput");
    if (kTypeahead) {
      const debouncedKanbanFilter = debounce((val) => {
        state.kanbanQuery = val;
        renderKanban();
        const refreshed = document.getElementById("kTypeaheadInput");
        if (refreshed) {
          refreshed.focus();
          refreshed.setSelectionRange(refreshed.value.length, refreshed.value.length);
        }
      }, 110);
      kTypeahead.addEventListener("input", (e) => debouncedKanbanFilter(e.target.value));
    }
    el.querySelectorAll("[data-kcol-more]").forEach((btn) =>
      btn.addEventListener("click", () => {
        const key = btn.dataset.kcolMore;
        const baseLimit = Number(btn.dataset.kcolDefaultLimit || 80) || 80;
        state.kanbanColLimits[key] = (state.kanbanColLimits[key] || baseLimit) + 80;
        renderKanban();
      })
    );

    // Kanban column manager (show/hide, arrow reorder, drag-header reorder, persisted per repo + mode)
    ensureKanbanColsMenuDismissal();
    const kColsBtn = document.getElementById("kColumnsBtn");
    const kColsMenu = document.getElementById("kColumnsMenu");
    if (kColsBtn && kColsMenu) {
      kColsBtn.addEventListener("click", (ev) => {
        ev.stopPropagation();
        state.kanbanColsMenuOpen = !state.kanbanColsMenuOpen;
        kColsMenu.hidden = !state.kanbanColsMenuOpen;
        kColsBtn.setAttribute("aria-expanded", String(state.kanbanColsMenuOpen));
      });
    }
    el.querySelectorAll("[data-kcol-toggle]").forEach((cb) => {
      cb.addEventListener("change", () => {
        const key = cb.dataset.kcolToggle;
        const nextHidden = new Set(hiddenSet);
        if (cb.checked) nextHidden.delete(key);
        else nextHidden.add(key);
        saveKanbanColumnPrefs(state.kanbanMode, {
          order: colPrefs.order.length ? orderedKeys : colPrefs.order,
          hidden: Array.from(nextHidden),
        });
        renderKanban();
      });
    });
    el.querySelectorAll("[data-kcol-hide]").forEach((btn) => {
      btn.addEventListener("click", (ev) => {
        ev.stopPropagation();
        const key = btn.dataset.kcolHide;
        const nextHidden = new Set(hiddenSet);
        nextHidden.add(key);
        saveKanbanColumnPrefs(state.kanbanMode, {
          order: colPrefs.order.length ? orderedKeys : colPrefs.order,
          hidden: Array.from(nextHidden),
        });
        renderKanban();
      });
    });
    el.querySelectorAll("[data-kcol-unhide]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const key = btn.dataset.kcolUnhide;
        const nextHidden = new Set(hiddenSet);
        nextHidden.delete(key);
        saveKanbanColumnPrefs(state.kanbanMode, {
          order: colPrefs.order.length ? orderedKeys : colPrefs.order,
          hidden: Array.from(nextHidden),
        });
        renderKanban();
      });
    });
    el.querySelectorAll("[data-kcol-move]").forEach((btn) => {
      btn.addEventListener("click", (ev) => {
        ev.stopPropagation();
        const key = btn.dataset.kcolMove;
        const dir = Number(btn.dataset.kcolDir || 0);
        if (!key || !dir) return;
        const inMenu = Boolean(btn.closest("#kColumnsMenu"));
        let nextOrder;
        if (inMenu) {
          nextOrder = moveKanbanColumnInOrder(orderedKeys, key, dir);
        } else {
          // Move relative to visible neighbors so clicking ←/→ always shifts past hidden columns visibly
          const visKeys = visibleCols.map((c) => c.key);
          const vIdx = visKeys.indexOf(key);
          const targetVisKey = visKeys[vIdx + dir];
          nextOrder = targetVisKey
            ? reorderKanbanColumns(orderedKeys, key, targetVisKey)
            : moveKanbanColumnInOrder(orderedKeys, key, dir);
        }
        saveKanbanColumnPrefs(state.kanbanMode, { order: nextOrder, hidden: Array.from(hiddenSet) });
        renderKanban();
      });
    });
    const showAllHandler = () => {
      saveKanbanColumnPrefs(state.kanbanMode, {
        order: colPrefs.order.length ? orderedKeys : [],
        hidden: [],
      });
      renderKanban();
    };
    const kColsShowAllBtn = document.getElementById("kColsShowAllBtn");
    if (kColsShowAllBtn) kColsShowAllBtn.addEventListener("click", showAllHandler);
    const kHiddenShowAllBtn = document.getElementById("kHiddenShowAllBtn");
    if (kHiddenShowAllBtn) kHiddenShowAllBtn.addEventListener("click", showAllHandler);
    const kColsResetBtn = document.getElementById("kColsResetBtn");
    if (kColsResetBtn) {
      kColsResetBtn.addEventListener("click", () => {
        saveKanbanColumnPrefs(state.kanbanMode, { order: [], hidden: [] });
        renderKanban();
      });
    }
    const kNewStreamBtn = document.getElementById("kNewStreamBtn");
    if (kNewStreamBtn) {
      kNewStreamBtn.addEventListener("click", () => openCreateStreamModal());
    }
    const kColsNewStreamBtn = document.getElementById("kColsNewStreamBtn");
    if (kColsNewStreamBtn) {
      kColsNewStreamBtn.addEventListener("click", (ev) => {
        ev.stopPropagation();
        openCreateStreamModal();
      });
    }
    el.querySelectorAll("[data-stream-delete]").forEach((btn) => {
      btn.addEventListener("click", (ev) => {
        ev.stopPropagation();
        const sid = btn.dataset.streamDelete;
        if (sid) openDeleteStreamModal(sid);
      });
    });

    bindKanbanColumnReorder(el, state.kanbanMode, orderedKeys, hiddenSet);
    bindKanbanDrag(el);
    applyCollapsiblePanes(el);
  }

  // --- Tab 3: Epics & Specs ---
  function renderEpics() {
    const el = document.getElementById("panel-epics");
    const allSortedEpics = getSortedEpics(SNAP.epics || [], state.epicSort);
    const combinedEpicQuery = [state.globalQuery, state.epicQuery].filter(Boolean).join(" ").trim();
    const queryMatchedEpics = allSortedEpics.filter((e) =>
      matchesQuery(`${e.id} ${e.title} ${e.scope} ${e.stream_title} ${e.health || ""}`, combinedEpicQuery)
    );
    const statusCounts = {
      all: queryMatchedEpics.length,
      open: queryMatchedEpics.filter((e) => epicMatchesStatusFilter(e, "open")).length,
      attention: queryMatchedEpics.filter((e) => epicMatchesStatusFilter(e, "attention")).length,
      complete: queryMatchedEpics.filter((e) => epicMatchesStatusFilter(e, "complete")).length,
      deferred: queryMatchedEpics.filter((e) => epicMatchesStatusFilter(e, "deferred")).length,
    };
    const activeStatusFilter = state.epicStatusFilter || "all";
    const epics = queryMatchedEpics.filter((e) => epicMatchesStatusFilter(e, activeStatusFilter));
    const visibleEpics = epics.slice(0, state.epicLimit || 25);
    const remainingEpics = Math.max(0, epics.length - visibleEpics.length);

    const presentSidebar = pickPresentEpic(SNAP.items || [], allSortedEpics, { requireCards: false, snapshot: SNAP, worktreesData: state.worktreesData });
    const latestSidebarEpicId = presentSidebar.epicId;
    const highestSidebarEpicId = pickLatestActiveEpicId(SNAP.items || [], allSortedEpics, { requireCards: false, snapshot: SNAP, worktreesData: state.worktreesData });
    const liveSwarmEpicsSet = collectLiveSwarmContext(SNAP, state.worktreesData).liveSwarmEpics;
    const hasLatestInFiltered = Boolean(latestSidebarEpicId && latestSidebarEpicId !== "all" && epics.some((e) => e.id === latestSidebarEpicId));
    if (epics.length) {
      if (state.epicsAutoFollow && hasLatestInFiltered) {
        if (state.selectedEpicId !== latestSidebarEpicId) {
          state.selectedEpicId = latestSidebarEpicId;
          state.selectedSpecKey = "master";
        }
      } else if (!state.selectedEpicId || !epics.some((e) => e.id === state.selectedEpicId)) {
        state.selectedEpicId = hasLatestInFiltered ? latestSidebarEpicId : epics[0].id;
        state.selectedSpecKey = "master";
      }
    }
    const active = epics.find((e) => e.id === state.selectedEpicId) || epics[0] || null;
    const epicCards = active ? (SNAP.items || []).filter((i) => i.epic_id === active.id) : [];
    const epicDecisions = active ? (SNAP.decisions || []).filter((d) => d.epic_id === active.id) : [];

    const specTabs = [];
    if (active && active.master_doc) {
      const mTitle = String(active.master_doc.title || t("epics.master_label")).trim();
      specTabs.push({ key: "master", label: t("epics.master_tab", { title: mTitle }), doc: active.master_doc });
    }
    if (active) {
      (active.specs || []).forEach((sp, idx) => {
        specTabs.push({ key: `spec-${idx}`, label: sp.id, doc: sp });
      });
      specTabs.push({ key: "cards", label: `${t("epics.cards_tab")} (${epicCards.length})`, doc: null });
      specTabs.push({ key: "decisions", label: `${t("audit.decisions")} (${epicDecisions.length})`, doc: null });
    }

    if (specTabs.length && !specTabs.some((t) => t.key === state.selectedSpecKey)) {
      state.selectedSpecKey = specTabs[0].key;
    }
    const currentSpecTab = specTabs.find((t) => t.key === state.selectedSpecKey) || specTabs[0] || null;

    let readerHtml = "";
    let pendingSpecDoc = null;
    if (!active || !currentSpecTab) {
      readerHtml = `<div class="empty-state">${esc(t("epics.no_matching_epics"))}</div>`;
    } else if (currentSpecTab.doc) {
      const doc = currentSpecTab.doc;
      const hasDocMd = typeof doc.markdown === "string" && doc.markdown.length > 0;
      if (!hasDocMd && RUNTIME.doc_api) {
        pendingSpecDoc = doc;
      }
      readerHtml = `
        <div class="epic-doc-pathbar">
          <code>${esc(doc.rel_path)}</code>
        </div>
        <div class="md-body" id="epicSpecMdBody">${
          hasDocMd
            ? renderMarkdown(doc.markdown, doc)
            : RUNTIME.doc_api
            ? `<div style="color:var(--text-secondary);font-size:13px">${esc(t("epics.loading_spec"))}</div>`
            : renderMarkdown(doc.summary || "", doc)
        }</div>
      `;
    } else if (currentSpecTab.key === "cards") {
      readerHtml = epicCards.length
        ? `<table class="data-table">
            <thead><tr><th>ID</th><th>${esc(t("common.title"))}</th><th>${esc(t("epics.col_stage"))}</th><th>${esc(t("common.status"))}</th><th>${esc(t("epics.col_owner_lock"))}</th></tr></thead>
            <tbody>
              ${epicCards
                .map(
                  (c) => `<tr style="cursor:pointer" data-open-item="${esc(c.uid)}">
                <td><span class="pill pill-mono">${esc(c.id)}</span> ${c.priority != null ? `<span class="pill pill-prio">P${esc(c.priority)}</span>` : ""}</td>
                <td><strong>${esc(c.title)}</strong></td>
                <td>${esc(c.stage)}</td>
                <td>${
                  (() => {
                    const isPausedC = Boolean(c.hold || (c.awaiting && String(c.awaiting).trim()) || c.effective_status === "held");
                    const isLiveC = isCardActivelyExecutingByAgent(c, { snapshot: SNAP, worktreesData: state.worktreesData });
                    if (isLiveC) return `<span class="pill pill-claimed"><span class="pulse-dot"></span> ${esc(t("status.claimed"))}</span>`;
                    if (isPausedC) return `<span class="pill pill-held">${esc(c.hold ? t("card.paused_on_hold") : t("status.awaiting"))}</span>`;
                    if (c.claimed) return `<span class="pill pill-mono">${esc(t("status.in_progress"))}</span>`;
                    return `<span class="pill ${pillClass(c.effective_status)}">${esc(statusLabel(c.effective_status))}</span>`;
                  })()
                }</td>
                <td>${c.claimed ? esc(c.claimed_by) : esc(c.owner || "—")}${c.depends_on.length ? ` · ${esc(t("epics.deps_suffix", { count: c.depends_on.length }))}` : ""}</td>
              </tr>`
                )
                .join("")}
            </tbody>
          </table>`
        : `<div class="empty-state">${esc(t("epics.no_cards"))}</div>`;
    } else {
      readerHtml = epicDecisions.length
        ? `<div class="list-stack">${epicDecisions
            .map(
              (d) => `<button type="button" class="list-row" data-open-decision="${esc(d.uid)}">
            <div>
              <div class="list-row-title"><span class="pill pill-mono">${esc(d.id)}</span> ${esc(d.title)}</div>
              <div class="list-row-meta">${esc(d.summary)}</div>
            </div>
            ${d.standing ? `<span class="pill pill-ready">${esc(t("common.standing"))}</span>` : ""}
          </button>`
            )
            .join("")}</div>`
        : `<div class="empty-state">${esc(t("epics.no_decisions"))}</div>`;
    }

    const epicQuickTooltip = formatPresentEpicTooltip(presentSidebar, allSortedEpics);
    const showEpicHighest = Boolean(highestSidebarEpicId && highestSidebarEpicId !== "all" && highestSidebarEpicId !== latestSidebarEpicId);
    const epicRecentLbl = t("epics.recent_short");
    const epicQuickBtnHtml = latestSidebarEpicId && latestSidebarEpicId !== "all"
      ? (presentSidebar.mode === "active"
          ? `<button type="button" class="btn btn-sm is-active-epic" id="epicQuickLatest" aria-pressed="${Boolean(active && active.id === latestSidebarEpicId && activeStatusFilter === "all")}" title="${esc(epicQuickTooltip)}" style="margin-left:auto;white-space:nowrap"><span class="pulse-dot active-epic-dot" aria-hidden="true"></span> ${esc(t("epics.active_short"))}</button>`
          : epicRecentLbl === "Recent"
            ? `<button type="button" class="btn btn-sm" id="epicQuickLatest" aria-pressed="${Boolean(active && active.id === latestSidebarEpicId && activeStatusFilter === "all")}" title="${esc(epicQuickTooltip)}" style="margin-left:auto;white-space:nowrap">Recent</button>`
            : `<button type="button" class="btn btn-sm" id="epicQuickLatest" aria-pressed="${Boolean(active && active.id === latestSidebarEpicId && activeStatusFilter === "all")}" title="${esc(epicQuickTooltip)}" style="margin-left:auto;white-space:nowrap">${esc(epicRecentLbl)}</button>`)
      : "";

    el.innerHTML = `
      <div class="split-explorer">
        <aside class="epic-sidebar" data-collapse-key="epics:sidebar" aria-label="${esc(t("epics.sidebar_aria"))}">
          <div class="epic-sidebar-head">
            <span style="font-size:12.5px;font-weight:700;color:var(--text-primary);white-space:nowrap">${esc(t("tabs.epics"))} (${epics.length})</span>
            ${epicQuickBtnHtml}
            ${showEpicHighest ? `<button type="button" class="btn btn-sm btn-quiet" id="epicQuickHighest" aria-pressed="${Boolean(active && active.id === highestSidebarEpicId)}" title="${esc(t("progress_map.latest_title", { epic: highestSidebarEpicId }))}" style="white-space:nowrap">${esc(t("progress_map.latest"))}</button>` : ""}
            <select id="epicSortSel" aria-label="${esc(t("epics.sort_aria"))}" style="font-size:12px;padding:4px 6px;max-width:142px;min-width:0;border-radius:var(--radius-sm);border:1px solid var(--border-strong);background:var(--bg-surface);color:var(--text-primary)${latestSidebarEpicId && latestSidebarEpicId !== "all" ? "" : ";margin-left:auto"}">
              <option value="newest" ${state.epicSort === "newest" || state.epicSort === "num_desc" ? "selected" : ""}>${esc(t("epics.sort_newest"))}</option>
              <option value="oldest" ${state.epicSort === "oldest" || state.epicSort === "num_asc" ? "selected" : ""}>${esc(t("epics.sort_oldest"))}</option>
              <option value="updated" ${state.epicSort === "updated" ? "selected" : ""}>${esc(t("epics.sort_updated"))}</option>
              <option value="active" ${state.epicSort === "active" ? "selected" : ""}>${esc(t("epics.sort_active"))}</option>
            </select>
          </div>
          <div class="epic-sidebar-controls">
            <input type="search" id="epicSidebarSearch" class="inline-typeahead" list="epicSearchHints" value="${esc(state.epicQuery || "")}" placeholder="${esc(t("epics.search_placeholder"))}">
            <datalist id="epicSearchHints">
              ${allSortedEpics.slice(0, 60).map((e) => `<option value="${esc(e.id)}">${esc(e.title)}</option>`).join("")}
            </datalist>
            <div class="epic-status-chips" role="group" aria-label="${esc(t("epics.status_filter_aria"))}">
              <button type="button" class="filter-chip" data-epic-status-filter="all" aria-pressed="${activeStatusFilter === "all"}">${esc(t("epics.filter_all"))} (${statusCounts.all})</button>
              <button type="button" class="filter-chip" data-epic-status-filter="open" aria-pressed="${activeStatusFilter === "open"}">${esc(t("epics.filter_open"))} (${statusCounts.open})</button>
              ${statusCounts.attention > 0 ? `<button type="button" class="filter-chip is-bug-chip" data-epic-status-filter="attention" aria-pressed="${activeStatusFilter === "attention"}">${esc(t("epics.filter_attention"))} (${statusCounts.attention})</button>` : ""}
              <button type="button" class="filter-chip" data-epic-status-filter="complete" aria-pressed="${activeStatusFilter === "complete"}">${esc(t("epics.filter_complete"))} (${statusCounts.complete})</button>
              <button type="button" class="filter-chip" data-epic-status-filter="deferred" aria-pressed="${activeStatusFilter === "deferred"}">${esc(t("epics.filter_deferred"))} (${statusCounts.deferred})</button>
            </div>
          </div>
          ${
            visibleEpics.length
              ? visibleEpics
                  .map((e) => {
                    const tot = e.status_summary.total || 0;
                    const done = (e.status_summary.done || 0) + (e.status_summary.moved || 0);
                    const pct = tot ? Math.round((done / tot) * 100) : 0;
                    const shortDate = state.epicSort === "updated"
                      ? formatTimestamp(e.updated_at || e.last_checkpoint || "")
                      : String(e.updated_at || e.last_checkpoint || "").slice(0, 10);
                    const isLiveSwarmEp = liveSwarmEpicsSet.has(e.id);
                    return `<button type="button" class="epic-nav-item ${active && e.id === active.id ? "active" : ""}" data-select-epic="${esc(e.id)}">
                      <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap">
                        <span class="pill pill-mono" dir="ltr">${esc(e.id)}</span>
                        <span style="display:inline-flex;gap:4px;align-items:center;flex-wrap:wrap">
                          ${isLiveSwarmEp ? `<span class="pill pill-live-swarm"><span class="pulse-dot"></span> ${esc(t("overview.live_swarm_badge"))}</span>` : ""}
                          <span class="pill ${pillClass(e.health)}">${esc(statusLabel(e.health))}</span>
                        </span>
                      </div>
                      <div style="font-weight:600;font-size:13px;margin-top:4px">${esc(e.title)}</div>
                      <div style="font-size:11px;color:var(--text-secondary);margin-top:2px">
                        ${esc(e.stream_title)} · ${esc(t("progress_map.done_count", { done, total: tot }))} · ${esc(t("epics.specs_count", { count: (e.specs || []).length + (e.master_doc ? 1 : 0) }))}${shortDate ? " · " + esc(shortDate) : ""}
                      </div>
                      <div class="progress-bar"><div class="progress-fill" style="width:${pct}%"></div></div>
                    </button>`;
                  })
                  .join("")
              : `<div class="empty-state">${esc(t("epics.no_epics_match"))}</div>`
          }
          ${
            remainingEpics > 0
              ? `<div class="pane-load-more-bar">
                  <button type="button" class="btn btn-sm" id="epicLoadMoreBtn">${esc(t("epics.load_more", { count: remainingEpics }))}</button>
                  <button type="button" class="btn btn-sm btn-quiet" id="epicShowAllBtn">${esc(t("epics.show_all_count", { count: epics.length }))}</button>
                </div>`
              : ""
          }
        </aside>
        <div class="panel" data-collapse-key="epics:reader">
          ${
            active
              ? `<div class="pane-header-bar" style="align-items:flex-start">
                  <div style="flex:1 1 auto;min-width:0">
                    <div class="k-card-meta" style="margin-bottom:6px">
                      <span class="pill pill-mono">${esc(active.id)}</span>
                      <span class="pill ${pillClass(active.health)}">${esc(statusLabel(active.health))}</span>
                      <span class="pill">${esc(active.stream_title)}</span>
                      ${renderPrivacyBadgeHtml(Boolean(active.private), { short: true })}
                      ${active.last_checkpoint ? `<span class="pill">${esc(t("epics.checkpoint_prefix"))} ${esc(active.last_checkpoint)}</span>` : ""}
                      ${(() => {
                        const eTel = active.telemetry || (SNAP.telemetry && SNAP.telemetry.by_epic && SNAP.telemetry.by_epic[active.id]) || null;
                        const eTelTxt = formatTelemetrySummary(eTel);
                        return eTelTxt ? `<span class="pill pill-mono" title="${esc(t("epics.telemetry_title"))}">${esc(eTelTxt)}</span>` : "";
                      })()}
                    </div>
                    <h2 style="margin:0 0 6px;font-size:19px">${esc(active.title)}</h2>
                    ${active.scope ? `<p style="margin:0;color:var(--text-secondary);font-size:13px">${esc(active.scope)}</p>` : ""}
                  </div>
                  <div class="epic-action-bar">
                    <button type="button" class="btn btn-sm btn-action" data-jump-dag="${esc(active.id)}">⑂ ${esc(t("epics.view_dag"))}</button>
                    <button type="button" class="btn btn-sm btn-action" data-jump-kanban-epic="${esc(active.id)}">▦ ${esc(t("epics.open_in_kanban"))}</button>
                    ${currentSpecTab && currentSpecTab.doc ? `<button type="button" class="btn btn-sm btn-action" data-copy-path="${esc(currentSpecTab.doc.path)}">📋 ${esc(t("epics.copy_path"))}</button>` : ""}
                  </div>
                </div>

                <div class="spec-pills" role="tablist" aria-label="${esc(t("epics.docs_tablist_aria"))}">
                  ${specTabs
                    .map(
                      (t) => `<button type="button" class="spec-pill ${currentSpecTab && t.key === currentSpecTab.key ? "active" : ""}" data-select-spec="${esc(t.key)}" title="${esc(t.label)}">${esc(t.label)}</button>`
                    )
                    .join("")}
                </div>
                <div>${readerHtml}</div>`
              : readerHtml
          }
        </div>
      </div>
    `;

    const epicSearchInput = document.getElementById("epicSidebarSearch");
    if (epicSearchInput) {
      const debouncedEpicSearch = debounce((val) => {
        state.epicQuery = val;
        state.epicLimit = 25;
        renderEpics();
        const refreshed = document.getElementById("epicSidebarSearch");
        if (refreshed) {
          refreshed.focus();
          refreshed.setSelectionRange(refreshed.value.length, refreshed.value.length);
        }
      }, 110);
      epicSearchInput.addEventListener("input", (e) => debouncedEpicSearch(e.target.value));
    }
    const epicMoreBtn = document.getElementById("epicLoadMoreBtn");
    if (epicMoreBtn) {
      epicMoreBtn.addEventListener("click", () => {
        state.epicLimit = (state.epicLimit || 25) + 25;
        renderEpics();
      });
    }
    const epicAllBtn = document.getElementById("epicShowAllBtn");
    if (epicAllBtn) {
      epicAllBtn.addEventListener("click", () => {
        state.epicLimit = epics.length;
        renderEpics();
      });
    }
    const epicLatestBtn = document.getElementById("epicQuickLatest");
    if (epicLatestBtn && latestSidebarEpicId && latestSidebarEpicId !== "all") {
      epicLatestBtn.addEventListener("click", () => {
        state.epicsAutoFollow = true;
        state.epicQuery = "";
        state.epicStatusFilter = "all";
        state.epicSort = "newest";
        state.selectedEpicId = latestSidebarEpicId;
        state.selectedSpecKey = "master";
        renderEpics();
      });
    }
    const epicHighestBtn = document.getElementById("epicQuickHighest");
    if (epicHighestBtn && showEpicHighest) {
      epicHighestBtn.addEventListener("click", () => {
        state.epicsAutoFollow = false;
        state.epicQuery = "";
        state.epicStatusFilter = "all";
        state.epicSort = "newest";
        state.selectedEpicId = highestSidebarEpicId;
        state.selectedSpecKey = "master";
        renderEpics();
      });
    }
    el.querySelectorAll("[data-epic-status-filter]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.epicStatusFilter = btn.dataset.epicStatusFilter || "all";
        state.epicLimit = 25;
        renderEpics();
      });
    });
    const epicSortSel = document.getElementById("epicSortSel");
    if (epicSortSel) {
      epicSortSel.addEventListener("change", (e) => {
        state.epicSort = e.target.value;
        renderEpics();
      });
    }
    el.querySelectorAll("[data-select-epic]").forEach((b) =>
      b.addEventListener("click", () => {
        state.epicsAutoFollow = false;
        state.selectedEpicId = b.dataset.selectEpic;
        state.selectedSpecKey = "master";
        renderEpics();
      })
    );
    el.querySelectorAll("[data-select-spec]").forEach((b) =>
      b.addEventListener("click", () => {
        state.selectedSpecKey = b.dataset.selectSpec;
        renderEpics();
      })
    );
    if (pendingSpecDoc && RUNTIME.doc_api) {
      const specUid = pendingSpecDoc.id ? `spec/${active.id}/${pendingSpecDoc.id}` : "";
      loadDocMarkdown({ uid: specUid, path: pendingSpecDoc.rel_path || pendingSpecDoc.path }).then((docData) => {
        if (state.selectedEpicId !== active.id) return;
        const bodyEl = document.getElementById("epicSpecMdBody");
        if (docData && typeof docData.markdown === "string") {
          pendingSpecDoc.markdown = docData.markdown;
          if (bodyEl) bodyEl.innerHTML = renderMarkdown(docData.markdown, pendingSpecDoc);
        } else if (bodyEl) {
          bodyEl.innerHTML = renderMarkdown(pendingSpecDoc.summary || `_${t("epics.preview_unavailable")}_`, pendingSpecDoc);
        }
      });
    }
    applyCollapsiblePanes(el);
  }

  // --- Tab 4: Interactive Dependency Graph (DAG) ---
  function renderDag(targetEl) {
    stopDagRuntime();
    const el = targetEl || document.getElementById("graphsContentHost") || document.getElementById("panel-graphs") || document.getElementById("panel-dag");
    if (!el) return;
    const sortedEpics = getSortedEpics(SNAP.epics || [], "newest");
    const epicById = new Map(sortedEpics.map((e) => [e.id, e]));
    const allNodes = (SNAP.dag && SNAP.dag.nodes) || [];
    const allEdges = (SNAP.dag && SNAP.dag.edges) || [];

    const presentDag = pickPresentEpic(allNodes, sortedEpics, { requireCards: true, snapshot: SNAP, worktreesData: state.worktreesData });
    const latestEpicId = presentDag.epicId;
    const highestDagEpicId = pickLatestActiveEpicId(allNodes, sortedEpics, { requireCards: true, snapshot: SNAP, worktreesData: state.worktreesData });

    if (state.dagAutoFollow) {
      if (state.dagEpic === null) {
        state.dagEpic = allNodes.length <= 80 ? "all" : latestEpicId;
      } else if (state.dagEpic !== "all" || allNodes.length > 80) {
        state.dagEpic = latestEpicId;
      }
    } else if (state.dagEpic === null || (state.dagEpic !== "all" && !allNodes.some((n) => n.epic_id === state.dagEpic))) {
      state.dagEpic = allNodes.length <= 80 ? "all" : latestEpicId;
    }

    const nodes = allNodes.filter((n) => {
      if (state.dagEpic !== "all" && n.epic_id !== state.dagEpic) return false;
      if (state.globalQuery && !matchesQuery(`${n.id} ${n.title} ${n.epic_id}`, state.globalQuery)) return false;
      return true;
    });
    const nodeSet = new Set(nodes.map((n) => n.uid));
    const nodeByUid = new Map(nodes.map((n) => [n.uid, n]));
    const edges = allEdges.filter((e) => {
      if (!nodeSet.has(e.from) || !nodeSet.has(e.to)) return false;
      if (!state.dagShowRelated && e.rel === "related") return false;
      return true;
    });

    const uniqueEpics = Array.from(new Set(nodes.map((n) => n.epic_id)));
    const useClusterLayout = state.dagEpic === "all" && uniqueEpics.length > 1 && state.dagLayout === "cluster";

    const NODE_W = 224;
    const NODE_H = 68;
    const COL_GAP = 64;
    const ROW_GAP = 20;
    const pos = new Map();
    const clusterBoxes = [];
    let minX = 0;
    let minY = 0;
    let maxW = 900;
    let maxH = 480;

    if (useClusterLayout) {
      const epicOrder = new Map(sortedEpics.map((e, idx) => [e.id, idx]));
      const byEpic = new Map();
      nodes.forEach((n) => {
        if (!byEpic.has(n.epic_id)) byEpic.set(n.epic_id, []);
        byEpic.get(n.epic_id).push(n);
      });
      const orderedEpicIds = Array.from(byEpic.keys()).sort((a, b) => {
        const ia = epicOrder.has(a) ? epicOrder.get(a) : 999999;
        const ib = epicOrder.has(b) ? epicOrder.get(b) : 999999;
        return ia - ib || naturalCmp(b, a);
      });

      const PAD_X = 20;
      const HEADER_H = 38;
      const PAD_BOTTOM = 18;
      const CLUSTER_GAP = 28;

      // Measure every epic cluster first so we can choose a balanced landscape row width matching the viewport
      const clusterSpecs = orderedEpicIds.map((epId) => {
        const epNodes = byEpic.get(epId);
        const byCol = new Map();
        epNodes.forEach((n) => {
          const d = n.depth || 0;
          if (!byCol.has(d)) byCol.set(d, []);
          byCol.get(d).push(n);
        });
        const cols = Array.from(byCol.keys()).sort((a, b) => a - b);
        let maxRows = 1;
        cols.forEach((c) => {
          const arr = byCol.get(c);
          arr.sort((a, b) => naturalCmp(a.id, b.id));
          maxRows = Math.max(maxRows, arr.length);
        });
        const innerW = cols.length * NODE_W + Math.max(0, cols.length - 1) * COL_GAP;
        const innerH = maxRows * NODE_H + Math.max(0, maxRows - 1) * ROW_GAP;
        const boxW = innerW + PAD_X * 2;
        const boxH = HEADER_H + innerH + PAD_BOTTOM;
        return { epId, epNodes, byCol, cols, boxW, boxH };
      });

      const totalArea = clusterSpecs.reduce((acc, s) => acc + (s.boxW + CLUSTER_GAP) * (s.boxH + CLUSTER_GAP), 0);
      const maxSingleW = clusterSpecs.reduce((acc, s) => Math.max(acc, s.boxW), 1200);
      const stageAspect = Math.max(1.4, Math.min(2.4, (el.clientWidth || 1200) / 620));
      const TARGET_ROW_W = Math.max(maxSingleW + 48, Math.round(Math.sqrt(totalArea * stageAspect * 1.15)));

      let cursorX = 24;
      let cursorY = 24;
      let rowHeight = 0;
      maxW = 0;
      maxH = 0;

      clusterSpecs.forEach(({ epId, epNodes, byCol, cols, boxW, boxH }) => {
        if (cursorX > 24 && cursorX + boxW > TARGET_ROW_W) {
          cursorX = 24;
          cursorY += rowHeight + CLUSTER_GAP;
          rowHeight = 0;
        }

        const epMeta = epicById.get(epId);
        clusterBoxes.push({
          epicId: epId,
          title: epMeta ? epMeta.title : epId,
          count: epNodes.length,
          health: epMeta ? epMeta.health : "",
          x: cursorX,
          y: cursorY,
          w: boxW,
          h: boxH,
        });

        cols.forEach((colKey, ci) => {
          const arr = byCol.get(colKey);
          arr.forEach((n, ri) => {
            pos.set(n.uid, {
              x: cursorX + PAD_X + ci * (NODE_W + COL_GAP),
              y: cursorY + HEADER_H + ri * (NODE_H + ROW_GAP),
            });
          });
        });

        maxW = Math.max(maxW, cursorX + boxW + 24);
        maxH = Math.max(maxH, cursorY + boxH + 24);
        cursorX += boxW + CLUSTER_GAP;
        rowHeight = Math.max(rowHeight, boxH);
      });
      maxW = Math.max(maxW, 600);
      maxH = Math.max(maxH, 420);
    } else {
      const byCol = new Map();
      nodes.forEach((n) => {
        const col = n.depth || 0;
        if (!byCol.has(col)) byCol.set(col, []);
        byCol.get(col).push(n);
      });
      const sortedCols = Array.from(byCol.keys()).sort((a, b) => a - b);
      maxW = 0;
      maxH = 0;
      sortedCols.forEach((colIdx, ci) => {
        const colNodes = byCol.get(colIdx);
        colNodes.sort((a, b) => naturalCmp(a.epic_id, b.epic_id) || naturalCmp(a.id, b.id));
        colNodes.forEach((n, ri) => {
          const x = 32 + ci * (NODE_W + COL_GAP);
          const y = 32 + ri * (NODE_H + ROW_GAP);
          pos.set(n.uid, { x, y });
          maxW = Math.max(maxW, x + NODE_W + 40);
          maxH = Math.max(maxH, y + NODE_H + 40);
        });
      });
      maxW = Math.max(maxW, 600);
      maxH = Math.max(maxH, 360);
    }

    const clustersSvg = clusterBoxes
      .map((cb) => {
        const lbl = `${cb.epicId} — ${cb.title}`;
        const shortLbl = lbl.length > Math.max(24, Math.floor((cb.w - 90) / 7)) ? lbl.slice(0, Math.max(20, Math.floor((cb.w - 90) / 7))) + "…" : lbl;
        return `<g class="dag-cluster" data-dag-focus-epic="${esc(cb.epicId)}">
          <rect x="${cb.x}" y="${cb.y}" width="${cb.w}" height="${cb.h}" rx="12" fill="color-mix(in srgb, var(--bg-elevated) 55%, transparent)" stroke="var(--border)" stroke-width="1.2" />
          <text x="${cb.x + 14}" y="${cb.y + 23}" font-size="12" font-weight="700" fill="var(--text-primary)" style="cursor:pointer">${esc(shortLbl)}</text>
          <text x="${cb.x + cb.w - 14}" y="${cb.y + 23}" text-anchor="end" font-family="var(--font-mono)" font-size="10.5" fill="var(--text-muted)">${esc(t("graphs.cards_count", { count: cb.count }))}</text>
        </g>`;
      })
      .join("");

    const edgesSvg = edges
      .map((e, idx) => {
        const src = pos.get(e.to);
        const dst = pos.get(e.from);
        if (!src || !dst) return "";
        const x1 = src.x + NODE_W;
        const y1 = src.y + NODE_H / 2;
        const x2 = dst.x;
        const y2 = dst.y + NODE_H / 2;
        const dx = Math.max(36, Math.abs(x2 - x1) * 0.42);
        const dPath = `M ${x1} ${y1} C ${x1 + dx} ${y1}, ${x2 - dx} ${y2}, ${x2} ${y2}`;
        const nFrom = nodeByUid.get(e.from);
        const nTo = nodeByUid.get(e.to);
        const isCrit = state.dagHighlightCritical && nFrom && nTo && nFrom.critical_path && nTo.critical_path && e.rel === "depends_on";
        const stroke = isCrit ? "#f59e0b" : e.rel === "moved_to" ? "#9333ea" : e.rel === "related" ? "#94a3b8" : "#64748b";
        const dash = e.rel === "related" ? ' stroke-dasharray="5 4"' : e.rel === "moved_to" ? ' stroke-dasharray="7 3"' : "";
        return `<path class="dag-edge" data-edge-idx="${idx}" data-from="${esc(e.from)}" data-to="${esc(e.to)}" d="${dPath}" fill="none" stroke="${stroke}" stroke-width="${isCrit ? 2.8 : 1.6}"${dash} marker-end="url(#dagArrow${isCrit ? "Crit" : ""})" opacity="${isCrit ? 0.95 : 0.72}" />`;
      })
      .join("");

    const nodesSvg = nodes
      .map((n) => {
        const p = pos.get(n.uid);
        if (!p) return "";
        const col = n.is_bug && !["done", "moved", "dropped"].includes(n.status) ? "#dc2626" : statusColor(n.effective_status);
        const ring = n.claimed
          ? ' stroke="#06b6d4" stroke-width="2.6"'
          : n.is_bug && !["done", "moved", "dropped"].includes(n.status)
          ? ' stroke="#dc2626" stroke-width="2.2"'
          : state.dagHighlightCritical && n.critical_path
          ? ' stroke="#f59e0b" stroke-width="2.4"'
          : ' stroke="var(--border-strong)" stroke-width="1.2"';
        const shortTitle = n.title.length > 28 ? n.title.slice(0, 27) + "…" : n.title;
        const bugTag = n.is_bug ? `BUG${n.severity ? " " + n.severity : ""} · ` : "";
        const subText = n.claimed
          ? `${bugTag}${t("status.claimed")} · ${n.claimed_by || "agent"}`
          : `${bugTag}${statusLabel(n.effective_status)}${n.critical_path ? " · " + t("graphs.critical_path_tag") : ""}`;
        return `<g class="dag-node" data-dag-uid="${esc(n.uid)}" transform="translate(${p.x},${p.y})" style="cursor:pointer">
          <title>${esc(`${n.id} (${n.epic_id}) — ${n.title} [${subText}]`)}</title>
          <rect class="dag-card-bg" width="${NODE_W}" height="${NODE_H}" rx="8" fill="var(--bg-elevated)"${ring} />
          <rect width="6" height="${NODE_H}" rx="2" fill="${col}" />
          <text x="14" y="21" font-family="var(--font-mono)" font-size="11" font-weight="700" fill="${col}">${esc(n.id)}</text>
          <text x="${NODE_W - 10}" y="21" text-anchor="end" font-size="10" fill="var(--text-muted)">${esc(n.epic_id)}</text>
          <text x="14" y="40" font-size="12" font-weight="600" fill="var(--text-primary)">${esc(shortTitle)}</text>
          <text x="14" y="56" font-size="10.5" fill="${n.claimed ? "#06b6d4" : "var(--text-secondary)"}">${esc(subText)}</text>
        </g>`;
      })
      .join("");

    const showMinimap = nodes.length > 6;
    const minimapRects = showMinimap
      ? (clusterBoxes.length
          ? clusterBoxes
              .map(
                (cb) =>
                  `<rect x="${cb.x}" y="${cb.y}" width="${cb.w}" height="${cb.h}" rx="12" fill="var(--bg-subtle)" stroke="var(--border-strong)" stroke-width="4" opacity="0.9" />`
              )
              .join("")
          : nodes
              .map((n) => {
                const p = pos.get(n.uid);
                if (!p) return "";
                return `<rect x="${p.x}" y="${p.y}" width="${NODE_W}" height="${NODE_H}" rx="12" fill="${statusColor(n.effective_status)}" opacity="0.85" />`;
              })
              .join(""))
      : "";

    const dagTooltip = formatPresentEpicTooltip(presentDag, sortedEpics);
    const showDagHighest = Boolean(highestDagEpicId && highestDagEpicId !== "all" && highestDagEpicId !== latestEpicId);
    const dagQuickBtnHtml = presentDag.mode === "active"
      ? `<button type="button" class="is-active-epic" id="dagQuickLatest" aria-pressed="${state.dagEpic === latestEpicId}" title="${esc(dagTooltip)}"><span class="pulse-dot active-epic-dot" aria-hidden="true"></span> ${esc(t("progress_map.active_epic"))}</button>`
      : `<button type="button" id="dagQuickLatest" aria-pressed="${state.dagEpic === latestEpicId}" title="${esc(dagTooltip)}">${esc(t("progress_map.recent_epic"))}</button>`;

    el.innerHTML = `
      <div class="toolbar">
        <div class="toolbar-group">
          <div class="segmented" role="group" aria-label="${esc(t("graphs.quick_scope_aria"))}">
            <button type="button" id="dagQuickAll" aria-pressed="${state.dagEpic === "all"}">${esc(t("graphs.all_epics_btn"))}</button>
            ${dagQuickBtnHtml}
            ${showDagHighest ? `<button type="button" id="dagQuickHighest" aria-pressed="${state.dagEpic === highestDagEpicId}" title="${esc(t("progress_map.latest_title", { epic: highestDagEpicId }))}">${esc(t("progress_map.latest"))}</button>` : ""}
          </div>
          <select id="dagEpicSel" aria-label="${esc(t("graphs.select_epic_aria"))}" style="max-width:380px">
            <option value="all" ${state.dagEpic === "all" ? "selected" : ""}>${esc(t("progress_map.all_epics_option", { count: allNodes.length }))}</option>
            ${sortedEpics
              .map((e) => {
                const marker = e.health === "active" || e.health === "attention" ? "● " : e.health === "complete" ? "✓ " : "";
                return `<option value="${esc(e.id)}" ${state.dagEpic === e.id ? "selected" : ""}>${marker}${esc(e.id)} — ${esc(e.title.slice(0, 44))}</option>`;
              })
              .join("")}
          </select>
          ${
            state.dagEpic === "all" && uniqueEpics.length > 1
              ? `<div class="segmented" role="group" aria-label="${esc(t("graphs.all_epics_layout_aria"))}">
                  <button type="button" data-dag-layout="cluster" aria-pressed="${state.dagLayout === "cluster"}">${esc(t("graphs.group_by_epic"))}</button>
                  <button type="button" data-dag-layout="flat" aria-pressed="${state.dagLayout === "flat"}">${esc(t("graphs.flat_depth"))}</button>
                </div>`
              : ""
          }
          <label class="checkbox-label">
            <input type="checkbox" id="dagCritChk" ${state.dagHighlightCritical ? "checked" : ""}> ${esc(t("graphs.highlight_critical"))}
          </label>
          <label class="checkbox-label">
            <input type="checkbox" id="dagRelChk" ${state.dagShowRelated ? "checked" : ""}> ${esc(t("graphs.show_related"))}
          </label>
        </div>
        <div class="toolbar-group">
          <button type="button" class="btn btn-sm" id="dagZoomOut" aria-label="${esc(t("graphs.zoom_out"))}" title="${esc(t("graphs.zoom_out"))} (−)">−</button>
          <span class="pill pill-mono" id="dagZoomVal" style="min-width:52px;justify-content:center">${Math.round((state.dagZoom || 1) * 100)}%</span>
          <button type="button" class="btn btn-sm" id="dagZoomIn" aria-label="${esc(t("graphs.zoom_in"))}" title="${esc(t("graphs.zoom_in"))} (+)">+</button>
          <button type="button" class="btn btn-sm" id="dagFit" title="${esc(t("graphs.fit_title"))}">${esc(t("graphs.fit_btn"))}</button>
          <button type="button" class="btn btn-sm" id="dagReset" title="${esc(t("graphs.reset_zoom"))} (1)">100%</button>
        </div>
      </div>

      <div class="dag-stage" id="dagStage" tabindex="0" aria-label="${esc(t("graphs.canvas_aria"))}">
        ${
          nodes.length
            ? `<svg class="dag-canvas" id="dagSvg" viewBox="0 0 1200 620" preserveAspectRatio="xMinYMin meet">
                <defs>
                  <marker id="dagArrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                    <path d="M 0 1 L 10 5 L 0 9 z" fill="#64748b" />
                  </marker>
                  <marker id="dagArrowCrit" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                    <path d="M 0 1 L 10 5 L 0 9 z" fill="#f59e0b" />
                  </marker>
                </defs>
                <g id="dagViewport" transform="translate(${state.dagPanX},${state.dagPanY}) scale(${state.dagZoom || 1})">
                  ${clustersSvg}
                  ${edgesSvg}
                  ${nodesSvg}
                </g>
              </svg>
              ${
                showMinimap
                  ? `<div class="dag-minimap" id="dagMinimap" title="${esc(t("graphs.minimap_title"))}">
                      <svg viewBox="0 0 ${maxW} ${maxH}" preserveAspectRatio="xMidYMid meet">
                        ${minimapRects}
                        <rect id="dagMinimapVp" x="0" y="0" width="${maxW}" height="${maxH}" fill="color-mix(in srgb, var(--accent) 18%, transparent)" stroke="var(--accent)" stroke-width="${Math.max(10, Math.round(Math.max(maxW, maxH) * 0.006))}" />
                      </svg>
                    </div>`
                  : ""
              }
              <div class="dag-hint-chip">${esc(t("graphs.hint_chip"))}</div>`
            : `<div class="empty-state">${esc(t("graphs.empty_dag"))}</div>`
        }
      </div>

      <div class="dag-legend">
        <span><span class="legend-dot" style="background:#06b6d4"></span>${esc(t("overview.kpi_claimed"))}</span>
        <span><span class="legend-dot" style="background:#059669"></span>${esc(t("status.ready"))}</span>
        <span><span class="legend-dot" style="background:#f59e0b"></span>${esc(t("graphs.legend_held_critical"))}</span>
        <span><span class="legend-dot" style="background:#dc2626"></span>${esc(t("status.blocked"))}</span>
        <span><span class="legend-dot" style="background:#10b981"></span>${esc(t("status.done"))}</span>
        <span><span class="legend-dot" style="background:#9333ea"></span>${esc(t("graphs.legend_moved_to"))}</span>
        <span style="margin-left:auto">${esc(t("graphs.nodes_edges_count", { nodes: nodes.length, edges: edges.length }))}${useClusterLayout ? " · " + esc(t("graphs.click_epic_focus")) : ""}</span>
      </div>
    `;

    document.getElementById("dagEpicSel").addEventListener("change", (e) => {
      state.dagAutoFollow = false;
      state.dagEpic = e.target.value;
      state.dagZoom = null;
      renderDag();
    });
    const dagQuickAll = document.getElementById("dagQuickAll");
    if (dagQuickAll) {
      dagQuickAll.addEventListener("click", () => {
        state.dagAutoFollow = false;
        state.dagEpic = "all";
        state.dagZoom = null;
        renderDag();
      });
    }
    const dagQuickLatest = document.getElementById("dagQuickLatest");
    if (dagQuickLatest) {
      dagQuickLatest.addEventListener("click", () => {
        state.dagAutoFollow = true;
        state.dagEpic = latestEpicId;
        state.dagZoom = null;
        renderDag();
      });
    }
    const dagQuickHighest = document.getElementById("dagQuickHighest");
    if (dagQuickHighest && showDagHighest) {
      dagQuickHighest.addEventListener("click", () => {
        state.dagAutoFollow = false;
        state.dagEpic = highestDagEpicId;
        state.dagZoom = null;
        renderDag();
      });
    }
    el.querySelectorAll("[data-dag-layout]").forEach((btn) =>
      btn.addEventListener("click", () => {
        state.dagLayout = btn.dataset.dagLayout;
        state.dagZoom = null;
        renderDag();
      })
    );
    document.getElementById("dagCritChk").addEventListener("change", (e) => {
      state.dagHighlightCritical = e.target.checked;
      renderDag();
    });
    document.getElementById("dagRelChk").addEventListener("change", (e) => {
      state.dagShowRelated = e.target.checked;
      renderDag();
    });

    const stage = document.getElementById("dagStage");
    const svg = document.getElementById("dagSvg");
    if (!stage || !svg || !nodes.length) return;

    const MIN_ZOOM = 0.05;
    const MAX_ZOOM = 2.5;
    const ctrl = new AbortController();
    const sig = ctrl.signal;
    const reducedMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let glideRaf = null;
    let transformRaf = null;
    let cachedStageW = Math.max(320, stage.clientWidth || 1100);
    let cachedStageH = Math.max(320, stage.clientHeight || 620);
    const vpEl = document.getElementById("dagViewport");
    const zvEl = document.getElementById("dagZoomVal");
    const vpRectEl = document.getElementById("dagMinimapVp");

    const stopGlide = () => {
      if (glideRaf != null) {
        cancelAnimationFrame(glideRaf);
        glideRaf = null;
      }
      if (transformRaf != null) {
        cancelAnimationFrame(transformRaf);
        transformRaf = null;
      }
    };

    const getStageSize = () => ({
      w: cachedStageW,
      h: cachedStageH,
    });

    const syncSvgViewBox = () => {
      cachedStageW = Math.max(320, stage.clientWidth || cachedStageW || 1100);
      cachedStageH = Math.max(320, stage.clientHeight || cachedStageH || 620);
      svg.setAttribute("viewBox", `0 0 ${cachedStageW} ${cachedStageH}`);
      return { w: cachedStageW, h: cachedStageH };
    };

    const updateMinimap = () => {
      if (!vpRectEl) return;
      const z = state.dagZoom || 1;
      const vx = -state.dagPanX / z;
      const vy = -state.dagPanY / z;
      const vw = cachedStageW / z;
      const vh = cachedStageH / z;
      vpRectEl.setAttribute("x", String(vx));
      vpRectEl.setAttribute("y", String(vy));
      vpRectEl.setAttribute("width", String(vw));
      vpRectEl.setAttribute("height", String(vh));
    };

    const applyTransform = () => {
      if (vpEl) vpEl.setAttribute("transform", `translate(${state.dagPanX.toFixed(1)},${state.dagPanY.toFixed(1)}) scale(${state.dagZoom.toFixed(4)})`);
      if (zvEl) zvEl.textContent = `${Math.max(1, Math.round(state.dagZoom * 100))}%`;
      updateMinimap();
    };

    const scheduleApplyTransform = () => {
      if (transformRaf != null) return;
      transformRaf = requestAnimationFrame(() => {
        transformRaf = null;
        applyTransform();
      });
    };

    const fitToView = () => {
      stopGlide();
      const { w, h } = syncSvgViewBox();
      const pad = 32;
      const availW = Math.max(120, w - pad * 2);
      const availH = Math.max(120, h - pad * 2);
      const scale = Math.min(1.15, Math.max(MIN_ZOOM, Math.min(availW / maxW, availH / maxH)));
      state.dagZoom = scale;
      state.dagPanX = (w - maxW * scale) / 2 - minX * scale;
      state.dagPanY = Math.max(16, (h - maxH * scale) / 2 - minY * scale);
      applyTransform();
    };

    const zoomAt = (factor, anchorX, anchorY) => {
      stopGlide();
      const prev = state.dagZoom || 1;
      const next = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, prev * factor));
      if (Math.abs(next - prev) < 1e-4) return;
      const worldX = (anchorX - state.dagPanX) / prev;
      const worldY = (anchorY - state.dagPanY) / prev;
      state.dagZoom = next;
      state.dagPanX = anchorX - worldX * next;
      state.dagPanY = anchorY - worldY * next;
      applyTransform();
    };

    syncSvgViewBox();
    if (state.dagZoom == null) {
      fitToView();
    } else {
      applyTransform();
    }

    document.getElementById("dagZoomIn").addEventListener("click", () => {
      const { w, h } = getStageSize();
      zoomAt(1.25, w / 2, h / 2);
    }, { signal: sig });
    document.getElementById("dagZoomOut").addEventListener("click", () => {
      const { w, h } = getStageSize();
      zoomAt(0.8, w / 2, h / 2);
    }, { signal: sig });
    document.getElementById("dagFit").addEventListener("click", () => fitToView(), { signal: sig });
    document.getElementById("dagReset").addEventListener("click", () => {
      stopGlide();
      const { w, h } = syncSvgViewBox();
      state.dagZoom = 1;
      state.dagPanX = Math.max(20, (w - maxW) / 2);
      state.dagPanY = Math.max(20, (h - maxH) / 2);
      applyTransform();
    }, { signal: sig });

    // Pointer drag with smooth inertial glide on release (works even if drag begins over a card)
    let dragging = false;
    let activePointerId = null;
    let lastClientX = 0;
    let lastClientY = 0;
    let movedDist = 0;
    let downNodeUid = null;
    let downClusterEpic = null;
    const samples = [];

    stage.addEventListener("pointerdown", (e) => {
      if (e.button !== 0 || e.target.closest("#dagMinimap")) return;
      stopGlide();
      dragging = true;
      activePointerId = e.pointerId;
      lastClientX = e.clientX;
      lastClientY = e.clientY;
      movedDist = 0;
      const nodeEl = e.target.closest(".dag-node");
      downNodeUid = nodeEl ? nodeEl.dataset.dagUid : null;
      const clusterEl = !nodeEl ? e.target.closest(".dag-cluster") : null;
      downClusterEpic = clusterEl && e.target.tagName === "text" ? clusterEl.dataset.dagFocusEpic : null;
      samples.length = 0;
      samples.push({ x: e.clientX, y: e.clientY, t: performance.now() });
      stage.classList.add("dragging");
      try { stage.setPointerCapture(e.pointerId); } catch (err) {}
    }, { signal: sig });

    stage.addEventListener("pointermove", (e) => {
      if (!dragging || e.pointerId !== activePointerId) return;
      const dx = e.clientX - lastClientX;
      const dy = e.clientY - lastClientY;
      lastClientX = e.clientX;
      lastClientY = e.clientY;
      movedDist += Math.hypot(dx, dy);
      state.dagPanX += dx;
      state.dagPanY += dy;
      const now = performance.now();
      samples.push({ x: e.clientX, y: e.clientY, t: now });
      while (samples.length > 6 && now - samples[0].t > 90) samples.shift();
      scheduleApplyTransform();
    }, { signal: sig });

    const finishDrag = (e, cancelled) => {
      if (!dragging || e.pointerId !== activePointerId) return;
      dragging = false;
      activePointerId = null;
      stage.classList.remove("dragging");
      try { stage.releasePointerCapture(e.pointerId); } catch (err) {}

      if (!cancelled && movedDist < 6) {
        if (downNodeUid) {
          state.activeInspectorForm = null;
          openItemInspector(downNodeUid);
          return;
        }
        if (downClusterEpic) {
          state.dagAutoFollow = false;
          state.dagEpic = downClusterEpic;
          state.dagZoom = null;
          renderDag();
          return;
        }
      }

      if (cancelled || reducedMotion || samples.length < 2) return;
      const now = performance.now();
      let oldest = samples[0];
      for (let i = samples.length - 1; i >= 0; i--) {
        if (now - samples[i].t <= 95) oldest = samples[i];
      }
      const newest = samples[samples.length - 1];
      const dt = Math.max(10, newest.t - oldest.t);
      if (now - newest.t > 70) return; // User paused before releasing
      let vx = ((newest.x - oldest.x) / dt) * 16.67;
      let vy = ((newest.y - oldest.y) / dt) * 16.67;
      const speed = Math.hypot(vx, vy);
      if (speed < 1.2) return;
      const maxSpeed = 68;
      if (speed > maxSpeed) {
        vx = (vx / speed) * maxSpeed;
        vy = (vy / speed) * maxSpeed;
      }

      let prevT = performance.now();
      const stepGlide = (ts) => {
        const frameDt = Math.min(48, Math.max(4, ts - prevT));
        prevT = ts;
        const factor = frameDt / 16.67;
        state.dagPanX += vx * factor;
        state.dagPanY += vy * factor;
        const decay = Math.pow(0.92, factor);
        vx *= decay;
        vy *= decay;
        applyTransform();
        if (Math.hypot(vx, vy) > 0.25) {
          glideRaf = requestAnimationFrame(stepGlide);
        } else {
          glideRaf = null;
        }
      };
      glideRaf = requestAnimationFrame(stepGlide);
    };

    stage.addEventListener("pointerup", (e) => finishDrag(e, false), { signal: sig });
    stage.addEventListener("pointercancel", (e) => finishDrag(e, true), { signal: sig });

    // Native trackpad/wheel panning + Ctrl/Cmd+wheel (and trackpad pinch) cursor-anchored zoom
    stage.addEventListener("wheel", (e) => {
      e.preventDefault();
      stopGlide();
      const rect = stage.getBoundingClientRect();
      const px = e.clientX - rect.left;
      const py = e.clientY - rect.top;
      if (e.ctrlKey || e.metaKey) {
        const factor = Math.exp(-e.deltaY * 0.008);
        zoomAt(factor, px, py);
      } else {
        const mul = e.deltaMode === 1 ? 28 : 1;
        state.dagPanX -= e.deltaX * mul;
        state.dagPanY -= e.deltaY * mul;
        scheduleApplyTransform();
      }
    }, { passive: false, signal: sig });

    // Keyboard shortcuts when canvas is focused
    stage.addEventListener("keydown", (e) => {
      const { w, h } = getStageSize();
      if (e.key === "+" || e.key === "=") {
        e.preventDefault();
        zoomAt(1.25, w / 2, h / 2);
      } else if (e.key === "-" || e.key === "_") {
        e.preventDefault();
        zoomAt(0.8, w / 2, h / 2);
      } else if (e.key === "0") {
        e.preventDefault();
        fitToView();
      } else if (e.key === "1") {
        e.preventDefault();
        stopGlide();
        state.dagZoom = 1;
        state.dagPanX = Math.max(20, (w - maxW) / 2);
        state.dagPanY = Math.max(20, (h - maxH) / 2);
        applyTransform();
      } else if (e.key.startsWith("Arrow")) {
        e.preventDefault();
        stopGlide();
        const step = 64;
        if (e.key === "ArrowLeft") state.dagPanX += step;
        if (e.key === "ArrowRight") state.dagPanX -= step;
        if (e.key === "ArrowUp") state.dagPanY += step;
        if (e.key === "ArrowDown") state.dagPanY -= step;
        applyTransform();
      }
    }, { signal: sig });

    // Delegated O(degree) hover highlight for connected upstream/downstream edges & neighbor nodes
    const neighborsByUid = new Map();
    edges.forEach((e) => {
      if (!neighborsByUid.has(e.from)) neighborsByUid.set(e.from, new Set());
      if (!neighborsByUid.has(e.to)) neighborsByUid.set(e.to, new Set());
      neighborsByUid.get(e.from).add(e.to);
      neighborsByUid.get(e.to).add(e.from);
    });
    const nodeElByUid = new Map();
    stage.querySelectorAll(".dag-node").forEach((nEl) => {
      if (nEl.dataset.dagUid) nodeElByUid.set(nEl.dataset.dagUid, nEl);
    });
    const edgeElsByUid = new Map();
    stage.querySelectorAll(".dag-edge").forEach((eEl) => {
      const f = eEl.dataset.from;
      const t = eEl.dataset.to;
      if (f) {
        if (!edgeElsByUid.has(f)) edgeElsByUid.set(f, []);
        edgeElsByUid.get(f).push(eEl);
      }
      if (t) {
        if (!edgeElsByUid.has(t)) edgeElsByUid.set(t, []);
        edgeElsByUid.get(t).push(eEl);
      }
    });
    let activeHoverEls = [];
    let activeHoverUid = null;
    const clearHover = () => {
      if (!activeHoverEls.length && !activeHoverUid) return;
      stage.classList.remove("has-hover");
      activeHoverEls.forEach((n) => n.classList.remove("is-connected"));
      activeHoverEls = [];
      activeHoverUid = null;
    };
    svg.addEventListener("pointerover", (e) => {
      if (dragging) return;
      const nodeEl = e.target.closest(".dag-node");
      if (!nodeEl) return;
      const uid = nodeEl.dataset.dagUid;
      if (!uid || uid === activeHoverUid) return;
      clearHover();
      activeHoverUid = uid;
      stage.classList.add("has-hover");
      nodeEl.classList.add("is-connected");
      activeHoverEls.push(nodeEl);
      const nbrs = neighborsByUid.get(uid);
      if (nbrs) {
        nbrs.forEach((nuid) => {
          const other = nodeElByUid.get(nuid);
          if (other) {
            other.classList.add("is-connected");
            activeHoverEls.push(other);
          }
        });
      }
      const incEdges = edgeElsByUid.get(uid);
      if (incEdges) {
        incEdges.forEach((edgeEl) => {
          edgeEl.classList.add("is-connected");
          activeHoverEls.push(edgeEl);
        });
      }
    }, { signal: sig });
    svg.addEventListener("pointerout", (e) => {
      const nodeEl = e.target.closest(".dag-node");
      if (!nodeEl) return;
      const rel = e.relatedTarget && e.relatedTarget.closest ? e.relatedTarget.closest(".dag-node") : null;
      if (rel === nodeEl) return;
      clearHover();
    }, { signal: sig });

    // Interactive minimap pan/jump
    const minimap = document.getElementById("dagMinimap");
    if (minimap) {
      let miniDrag = false;
      const panFromMini = (clientX, clientY) => {
        const rect = minimap.getBoundingClientRect();
        const scale = Math.min(rect.width / maxW, rect.height / maxH);
        const offsetX = (rect.width - maxW * scale) / 2;
        const offsetY = (rect.height - maxH * scale) / 2;
        const worldX = (clientX - rect.left - offsetX) / scale;
        const worldY = (clientY - rect.top - offsetY) / scale;
        const { w, h } = getStageSize();
        const z = state.dagZoom || 1;
        state.dagPanX = w / 2 - worldX * z;
        state.dagPanY = h / 2 - worldY * z;
        applyTransform();
      };
      minimap.addEventListener("pointerdown", (e) => {
        e.stopPropagation();
        stopGlide();
        miniDrag = true;
        panFromMini(e.clientX, e.clientY);
        try { minimap.setPointerCapture(e.pointerId); } catch (err) {}
      }, { signal: sig });
      minimap.addEventListener("pointermove", (e) => {
        if (!miniDrag) return;
        panFromMini(e.clientX, e.clientY);
      }, { signal: sig });
      minimap.addEventListener("pointerup", () => { miniDrag = false; }, { signal: sig });
      minimap.addEventListener("pointercancel", () => { miniDrag = false; }, { signal: sig });
    }

    let resizeObs = null;
    if (typeof ResizeObserver === "function") {
      resizeObs = new ResizeObserver(() => {
        syncSvgViewBox();
        updateMinimap();
      });
      resizeObs.observe(stage);
    }

    dagCleanup = () => {
      stopGlide();
      ctrl.abort();
      if (resizeObs) resizeObs.disconnect();
    };
  }

  // --- Tab 5: Knowledge Graph & Universal Search ---
  function renderKnowledge(targetEl) {
    const el = targetEl || document.getElementById("graphsContentHost") || document.getElementById("panel-graphs") || document.getElementById("panel-knowledge");
    if (!el) return;
    const nodes = (SNAP.knowledge && SNAP.knowledge.nodes) || [];
    const edges = (SNAP.knowledge && SNAP.knowledge.edges) || [];
    const streams = SNAP.streams || [];
    const kinds = Array.from(new Set(nodes.map((n) => n.kind))).sort();
    const q = (state.kgQuery || state.globalQuery || "").trim();

    const matched = nodes.filter((n) => {
      if (state.kgKind !== "all" && n.kind !== state.kgKind) return false;
      if (state.kgStream !== "all" && n.stream_id !== state.kgStream) return false;
      if (state.kgStaleOnly && !n.stale) return false;
      if (q && !matchesQuery(`${n.id} ${n.label} ${n.kind} ${n.summary} ${(n.tags || []).join(" ")} ${n.rel_path}`, q)) {
        return false;
      }
      return true;
    });

    matched.sort((a, b) => {
      if (state.kgSort === "alpha") {
        return naturalCmp(a.label, b.label);
      }
      const na = epicNumOf(a);
      const nb = epicNumOf(b);
      const tieA = { num: na, key: a.id || a.label };
      const tieB = { num: nb, key: b.id || b.label };
      if (state.kgSort === "updated") {
        return compareDates(a.updated_at, b.updated_at, "desc", tieA, tieB);
      }
      if (state.kgSort === "oldest") {
        if ((na > 0) !== (nb > 0)) return na > 0 ? -1 : 1;
        if (na !== nb) return na - nb;
        return compareDates(a.updated_at, b.updated_at, "asc", tieA, tieB);
      }
      // Default: "newest" — highest Epic # first (monotonic newest-created order)
      if ((na > 0) !== (nb > 0)) return na > 0 ? -1 : 1;
      if (nb !== na) return nb - na;
      return compareDates(a.updated_at, b.updated_at, "desc", tieA, tieB);
    });

    if (!state.kgSelectedNodeId || !nodes.some((n) => n.id === state.kgSelectedNodeId)) {
      state.kgSelectedNodeId = matched[0] ? matched[0].id : null;
    }
    const selected = nodes.find((n) => n.id === state.kgSelectedNodeId) || null;
    const byId = new Map(nodes.map((n) => [n.id, n]));

    function kgShortLabel(node, maxLen) {
      const raw = String((node && node.label) || "").trim();
      if (!raw) return "";
      // Strip verbose leading prefixes ("Specification ", "Spec ") so structured IDs remain visible
      const stripped = raw
        .replace(/^Specification\s+/i, "")
        .replace(/^Spec\s+(?=\d{3}_)/i, "")
        .replace(/^Epic\s+(\d+)\s+Master\s+Orchestration\b.*$/i, "Epic $1 Master");
      if (stripped.length <= maxLen) return stripped;
      return stripped.slice(0, Math.max(4, maxLen - 1)).trimEnd() + "…";
    }

    let detailHtml = `<div class="empty-state">${esc(t("graphs.kg_select_prompt"))}</div>`;
    if (selected) {
      const incoming = edges.filter((e) => e.to === selected.id && byId.has(e.from));
      const outgoing = edges.filter((e) => e.from === selected.id && byId.has(e.to));

      const W = 440;
      const H = 290;
      const cx = W / 2;
      const cy = H / 2;
      const boxW = 124;
      const centerW = 128;
      const inSlice = incoming.slice(0, 6);
      const outSlice = outgoing.slice(0, 6);
      const svgParts = [];

      inSlice.forEach((e, idx) => {
        const y = ((idx + 1) * H) / (inSlice.length + 1);
        const target = byId.get(e.from);
        svgParts.push(`<line x1="${6 + boxW}" y1="${y}" x2="${cx - centerW / 2}" y2="${cy}" stroke="${REASON_COLORS[e.rel] || "#64748b"}" stroke-width="1.4"${REASON_DASH[e.rel] || ""}><title>${esc(e.rel)}</title></line>`);
        svgParts.push(
          `<g data-kg-select="${esc(target.id)}" style="cursor:pointer">
            <title>${esc(target.label)}</title>
            <rect x="6" y="${y - 15}" width="${boxW}" height="30" rx="6" fill="var(--bg-surface)" stroke="var(--border-strong)" />
            <text x="${6 + boxW / 2}" y="${y + 4}" text-anchor="middle" font-size="10" fill="var(--text-primary)">${esc(kgShortLabel(target, 18))}</text>
          </g>`
        );
      });
      outSlice.forEach((e, idx) => {
        const y = ((idx + 1) * H) / (outSlice.length + 1);
        const target = byId.get(e.to);
        svgParts.push(`<line x1="${cx + centerW / 2}" y1="${cy}" x2="${W - 6 - boxW}" y2="${y}" stroke="${REASON_COLORS[e.rel] || "var(--accent)"}" stroke-width="1.4"${REASON_DASH[e.rel] || ""}><title>${esc(e.rel)}</title></line>`);
        svgParts.push(
          `<g data-kg-select="${esc(target.id)}" style="cursor:pointer">
            <title>${esc(target.label)}</title>
            <rect x="${W - 6 - boxW}" y="${y - 15}" width="${boxW}" height="30" rx="6" fill="var(--bg-surface)" stroke="var(--accent)" />
            <text x="${W - 6 - boxW / 2}" y="${y + 4}" text-anchor="middle" font-size="10" fill="var(--text-primary)">${esc(kgShortLabel(target, 18))}</text>
          </g>`
        );
      });
      svgParts.push(
        `<g>
          <title>${esc(selected.label)}</title>
          <rect x="${cx - centerW / 2}" y="${cy - 22}" width="${centerW}" height="44" rx="8" fill="var(--accent)" />
          <text x="${cx}" y="${cy - 2}" text-anchor="middle" font-size="10" font-weight="700" fill="#fff">${esc(selected.kind.toUpperCase())}</text>
          <text x="${cx}" y="${cy + 12}" text-anchor="middle" font-size="10.5" fill="#fff">${esc(kgShortLabel(selected, 18))}</text>
        </g>`
      );

      const openAction = selected.item_uid
        ? `<button type="button" class="btn btn-primary btn-sm" data-open-item="${esc(selected.item_uid)}">${esc(t("graphs.open_full_record"))}</button>`
        : selected.kind === "decision"
        ? `<button type="button" class="btn btn-primary btn-sm" data-open-decision="${esc(selected.id.replace(/^decision\//, ""))}">${esc(t("modules.theory.open_decision"))}</button>`
        : selected.kind === "epic"
        ? `<button type="button" class="btn btn-primary btn-sm" data-jump-epic="${esc(selected.id.replace(/^epic\//, ""))}">${esc(t("overview.open_epic"))}</button>`
        : "";

      detailHtml = `
        <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px;flex-wrap:wrap">
          <div class="k-card-meta">
            <span class="pill pill-mono">${esc(selected.kind)}</span>
            <span class="pill">${esc(statusLabel(selected.status))}</span>
            ${selected.stale ? `<span class="pill pill-danger">${esc(t("kanban.stale_badge"))}</span>` : ""}
          </div>
          ${openAction}
        </div>
        <h3 style="margin:8px 0 4px;font-size:16px">${esc(selected.label)}</h3>
        ${selected.rel_path ? `<div style="font-size:12px;color:var(--text-secondary)"><code>${esc(selected.rel_path)}</code></div>` : ""}
        ${selected.summary ? `<p style="font-size:13px;color:var(--text-secondary);margin:8px 0">${esc(selected.summary)}</p>` : ""}

        <div class="kg-graph-box">
          <svg viewBox="0 0 ${W} ${H}" style="width:100%;height:100%">${svgParts.join("")}</svg>
        </div>

        <div style="font-size:12px">
          <strong>${esc(t("graphs.kg_outgoing", { count: outgoing.length }))}</strong>
          <div class="list-stack" style="margin:6px 0 12px">
            ${
              outgoing.length
                ? outgoing
                    .slice(0, 12)
                    .map((e) => {
                      const target = byId.get(e.to);
                      return `<button type="button" class="list-row" data-kg-select="${esc(target.id)}">
                        <span><span class="pill pill-mono">${esc(e.rel)}</span> ${esc(target.label)}</span>
                      </button>`;
                    })
                    .join("")
                : `<span style="color:var(--text-muted)">${esc(t("common.none"))}</span>`
            }
          </div>
          <strong>${esc(t("graphs.kg_incoming", { count: incoming.length }))}</strong>
          <div class="list-stack" style="margin-top:6px">
            ${
              incoming.length
                ? incoming
                    .slice(0, 12)
                    .map((e) => {
                      const f = byId.get(e.from);
                      return `<button type="button" class="list-row" data-kg-select="${esc(f.id)}">
                        <span><span class="pill pill-mono">${esc(e.rel)}</span> ${esc(f.label)}</span>
                      </button>`;
                    })
                    .join("")
                : `<span style="color:var(--text-muted)">${esc(t("common.none"))}</span>`
            }
          </div>
        </div>
      `;
    }

    const shownNodes = matched.slice(0, state.kgLimit);
    const remainingNodes = Math.max(0, matched.length - shownNodes.length);

    el.innerHTML = `
      <div class="toolbar">
        <div class="toolbar-group">
          <input type="search" id="kgSearchInput" value="${esc(state.kgQuery)}" placeholder="${esc(t("graphs.kg_search_placeholder"))}" style="min-width:240px">
          <select id="kgKindSel" aria-label="${esc(t("graphs.kg_kind_aria"))}">
            <option value="all">${esc(t("graphs.kg_all_kinds", { count: nodes.length }))}</option>
            ${kinds.map((k) => `<option value="${esc(k)}" ${state.kgKind === k ? "selected" : ""}>${esc(k)}</option>`).join("")}
          </select>
          <select id="kgStreamSel" aria-label="${esc(t("kanban.filter_stream_aria"))}">
            <option value="all">${esc(t("graphs.kg_all_streams"))}</option>
            ${streams.map((s) => `<option value="${esc(s.id)}" ${state.kgStream === s.id ? "selected" : ""}>${esc(s.title)}</option>`).join("")}
          </select>
          <select id="kgSortSel" aria-label="${esc(t("graphs.kg_sort_aria"))}">
            <option value="newest" ${state.kgSort === "newest" ? "selected" : ""}>${esc(t("graphs.kg_sort_newest"))}</option>
            <option value="oldest" ${state.kgSort === "oldest" ? "selected" : ""}>${esc(t("graphs.kg_sort_oldest"))}</option>
            <option value="updated" ${state.kgSort === "updated" ? "selected" : ""}>${esc(t("epics.sort_updated"))}</option>
            <option value="alpha" ${state.kgSort === "alpha" ? "selected" : ""}>${esc(t("graphs.kg_sort_alpha"))}</option>
          </select>
          <label class="checkbox-label">
            <input type="checkbox" id="kgStaleChk" ${state.kgStaleOnly ? "checked" : ""}> ${esc(t("graphs.kg_stale_only"))}
          </label>
        </div>
        <span class="pill">${esc(t("graphs.nodes_edges_count", { nodes: matched.length, edges: edges.length }))}</span>
      </div>

      <div class="kg-layout">
        <div class="panel">
          <div class="kg-results" id="kgResultsList">
            ${
              shownNodes.length
                ? shownNodes
                    .map((n) => {
                      const tsLabel = formatTimestamp(n.updated_at);
                      return `<button type="button" class="list-row" style="${selected && selected.id === n.id ? "border-color:var(--accent);background:var(--accent-soft)" : ""}" data-kg-select="${esc(n.id)}">
                <div style="min-width:0">
                  <div class="list-row-title"><span class="pill pill-mono">${esc(n.kind)}</span> ${esc(n.label)}</div>
                  <div class="list-row-meta">${tsLabel ? esc(tsLabel) + " · " : ""}${esc(n.rel_path || n.id)}${n.summary ? " — " + esc(n.summary.slice(0, 100)) : ""}</div>
                </div>
                ${n.stale ? `<span class="pill pill-danger">${esc(t("kanban.stale_badge"))}</span>` : `<span class="pill">${esc(statusLabel(n.status))}</span>`}
              </button>`;
                    })
                    .join("") +
                  (remainingNodes > 0
                    ? `<button type="button" class="btn btn-sm kg-load-more" id="kgLoadMoreBtn">${esc(t("graphs.show_more_remaining", { count: remainingNodes }))}</button>`
                    : "")
                : `<div class="empty-state">${esc(t("graphs.kg_empty"))}</div>`
            }
          </div>
        </div>
        <div class="panel">${detailHtml}</div>
      </div>
    `;

    const kgInput = document.getElementById("kgSearchInput");
    const debouncedKgSearch = debounce((val) => {
      state.kgQuery = val;
      state.kgLimit = 120;
      renderKnowledge();
      const refreshed = document.getElementById("kgSearchInput");
      if (refreshed) {
        refreshed.focus();
        refreshed.setSelectionRange(refreshed.value.length, refreshed.value.length);
      }
    }, 120);
    kgInput.addEventListener("input", (e) => {
      debouncedKgSearch(e.target.value);
    });
    document.getElementById("kgKindSel").addEventListener("change", (e) => {
      state.kgKind = e.target.value;
      state.kgLimit = 120;
      state.kgSelectedNodeId = null;
      renderKnowledge();
    });
    document.getElementById("kgStreamSel").addEventListener("change", (e) => {
      state.kgStream = e.target.value;
      state.kgLimit = 120;
      state.kgSelectedNodeId = null;
      renderKnowledge();
    });
    document.getElementById("kgSortSel").addEventListener("change", (e) => {
      state.kgSort = e.target.value;
      state.kgLimit = 120;
      state.kgSelectedNodeId = null;
      renderKnowledge();
    });
    document.getElementById("kgStaleChk").addEventListener("change", (e) => {
      state.kgStaleOnly = e.target.checked;
      state.kgLimit = 120;
      state.kgSelectedNodeId = null;
      renderKnowledge();
    });
    const loadMoreBtn = document.getElementById("kgLoadMoreBtn");
    if (loadMoreBtn) {
      loadMoreBtn.addEventListener("click", () => {
        state.kgLimit += 150;
        renderKnowledge();
      });
    }
  }

  function getRuleLayersCatalog() {
    return [
      {
        layer: "L1_host_safety",
        title: t("audit.layer1_title"),
        desc: t("audit.layer1_desc"),
        rules: [
          { code: "RL-04", title: t("audit.rl04_title") },
        ],
      },
      {
        layer: "L2_mechanical",
        title: t("audit.layer2_title"),
        desc: t("audit.layer2_desc"),
        rules: [
          { code: "RL-01", title: t("audit.rl01_title") },
          { code: "RL-02", title: t("audit.rl02_title") },
          { code: "RL-03", title: t("audit.rl03_title") },
        ],
      },
      {
        layer: "L3_repo_contract",
        title: t("audit.layer3_title"),
        desc: t("audit.layer3_desc"),
        rules: [
          { code: "RL-05", title: t("audit.rl05_title") },
          { code: "RL-06", title: t("audit.rl06_title") },
          { code: "RL-08", title: t("audit.rl08_title") },
          { code: "RL-09", title: t("audit.rl09_title") },
        ],
      },
      {
        layer: "L4_personal",
        title: t("audit.layer4_title"),
        desc: t("audit.layer4_desc"),
        rules: [
          { code: "RL-07", title: t("audit.rl07_title") },
        ],
      },
    ];
  }

  async function fetchRulesCheck(forceRefresh) {
    if (!RUNTIME.rules_check_api || state.rulesCheckLoading) return;
    state.rulesCheckLoading = true;
    state.rulesCheckError = "";
    if (forceRefresh && state.tab === "audit") renderAudit();
    try {
      const res = await fetch(RUNTIME.rules_check_api, { cache: "no-store" });
      const data = await res.json();
      if (!res.ok || !data || !data.report) {
        state.rulesCheckError = (data && (data.message || data.error)) || `HTTP ${res.status}`;
      } else {
        state.rulesCheckReport = data.report;
        state.rulesCheckRepo = getActiveRepoId();
      }
    } catch (err) {
      state.rulesCheckError = t("audit.rules_endpoint_unreachable");
    } finally {
      state.rulesCheckLoading = false;
      if (state.tab === "audit") renderAudit();
    }
  }

  // --- Tab 6: Audit & Rules ---
  function renderAudit() {
    const el = document.getElementById("panel-audit");
    const activeRepo = getActiveRepoId();
    if (RUNTIME.rules_check_api && state.rulesCheckRepo !== activeRepo && !state.rulesCheckLoading && !state.rulesCheckError) {
      fetchRulesCheck(false);
    }
    const q = (state.auditQuery || state.globalQuery || "").trim();
    const decFilterQ = [q, state.auditDecisionsQuery || ""].filter(Boolean).join(" ").trim();
    const decisions = (SNAP.decisions || [])
      .filter((d) => matchesQuery(`${d.id} ${d.title} ${d.epic_id} ${d.summary}`, decFilterQ))
      .slice();

    decisions.sort((a, b) => {
      const da = String(a.sort_date || a.date || "");
      const db = String(b.sort_date || b.date || "");
      if (state.auditSort === "oldest") {
        return compareDates(da, db, "asc", a.id, b.id);
      }
      if (state.auditSort === "epic") {
        return (epicNumOf(b) - epicNumOf(a)) || naturalCmp(b.epic_id, a.epic_id) || compareDates(da, db, "desc", a.id, b.id);
      }
      if (state.auditSort === "standing") {
        return (Number(Boolean(b.standing)) - Number(Boolean(a.standing))) || compareDates(da, db, "desc", a.id, b.id);
      }
      // Default: "newest"
      return compareDates(da, db, "desc", a.id, b.id);
    });
    const stale = ((SNAP.audit && SNAP.audit.stale_evidence) || [])
      .filter((s) => !q || matchesQuery(`${s.uid} ${s.title} ${(s.reasons || []).join(" ")}`, q))
      .slice()
      .sort((a, b) => {
        const ia = itemByUid(a.uid) || {};
        const ib = itemByUid(b.uid) || {};
        const na = epicNumOf(ia.epic_id ? ia : { id: a.uid });
        const nb = epicNumOf(ib.epic_id ? ib : { id: b.uid });
        const da = String(ia.updated_at || ia.updated || "");
        const db = String(ib.updated_at || ib.updated || "");
        if (state.auditSort === "oldest") {
          return (na - nb) || compareDates(da, db, "asc", a.uid, b.uid);
        }
        // "newest", "epic", "standing" — newest / highest epic first
        return (nb - na) || compareDates(da, db, "desc", a.uid, b.uid);
      });
    const awaiting = ((SNAP.audit && SNAP.audit.awaiting_owner) || [])
      .filter((a) => !q || matchesQuery(`${a.uid} ${a.id} ${a.title} ${a.epic_id} ${a.question || ""}`, q))
      .slice()
      .sort((a, b) => compareDates(a.updated_at || a.created, b.updated_at || b.created, state.auditSort === "oldest" ? "asc" : "desc", { num: epicNumOf(a), key: a.uid }, { num: epicNumOf(b), key: b.uid }));
    const followupsAll = ((SNAP.audit && SNAP.audit.overdue_ledger) || [])
      .filter((o) => !q || matchesQuery(`${o.uid} ${o.id} ${o.title} ${o.org || ""} ${o.contact || ""} ${o.epic_id || ""}`, q));
    const followupsOverdue = followupsAll.filter((o) => Boolean(o.overdue));
    const followupsUpcoming = followupsAll.filter((o) => !o.overdue);
    const inbox = (SNAP.owner_inbox || [])
      .slice()
      .sort((a, b) => {
        const pa = a.status === "pending" ? 0 : 1;
        const pb = b.status === "pending" ? 0 : 1;
        if (pa !== pb) return pa - pb;
        return compareDates(a.created || a.ts_utc, b.created || b.ts_utc, state.auditSort === "oldest" ? "asc" : "desc", a.id, b.id);
      });
    const errors = (SNAP.audit && SNAP.audit.parse_errors) || [];

    const activeQueueView =
      state.auditQueueView ||
      (stale.length ? "stale" : followupsAll.length ? "all_followups" : awaiting.length ? "awaiting" : "all_followups");

    const qLimit = state.auditQueueLimit || 25;
    let queueTotalCount = 0;
    let queueRowsHtml = "";
    if (activeQueueView === "stale") {
      queueTotalCount = stale.length;
      const shownStale = stale.slice(0, qLimit);
      queueRowsHtml = shownStale.length
        ? shownStale
            .map(
              (s) => `<button type="button" class="list-row" ${s.kind === "card" ? `data-open-item="${esc(s.uid)}"` : ""}>
                <div>
                  <div class="list-row-title"><span class="pill pill-mono">${esc(s.uid)}</span> ${esc(s.title)}</div>
                  <div class="list-row-meta">${esc((s.reasons || []).join("; "))}</div>
                </div>
                <span class="pill pill-danger">${esc(t("audit.needs_review"))}</span>
              </button>`
            )
            .join("")
        : `<div class="empty-state">${esc(t("audit.stale_empty"))}</div>`;
    } else if (activeQueueView === "awaiting") {
      queueTotalCount = awaiting.length;
      const shownAwaiting = awaiting.slice(0, qLimit);
      queueRowsHtml = shownAwaiting.length
        ? shownAwaiting
            .map(
              (a) => `<button type="button" class="list-row" data-open-item="${esc(a.uid)}">
                <div>
                  <div class="list-row-title"><span class="pill pill-mono">${esc(a.id)}</span> ${esc(a.title)}</div>
                  <div class="list-row-meta">${esc(a.epic_id)}${a.question ? " · " + esc(a.question) : ""}</div>
                </div>
                <span class="pill pill-held">${esc(t("audit.awaiting_owner"))}</span>
              </button>`
            )
            .join("")
        : `<div class="empty-state">${esc(t("audit.awaiting_empty"))}</div>`;
    } else {
      const fList =
        activeQueueView === "overdue"
          ? followupsOverdue
          : activeQueueView === "upcoming"
          ? followupsUpcoming
          : followupsAll;
      queueTotalCount = fList.length;
      const shownFList = fList.slice(0, qLimit);
      queueRowsHtml = shownFList.length
        ? shownFList
            .map(
              (o) => `<button type="button" class="list-row" data-open-item="${esc(o.uid)}">
                <div>
                  <div class="list-row-title"><span class="pill pill-mono">${esc(o.id)}</span> ${esc(o.title)}</div>
                  <div class="list-row-meta">${esc(o.org || o.epic_id)}${o.contact ? " · " + esc(o.contact) : ""} · ${esc(t("overview.due_prefix"))} ${esc(o.next_due)}</div>
                </div>
                <span class="pill ${o.overdue ? "pill-danger" : "pill-deferred"}">${o.overdue ? esc(t("modules.ops.kpi_overdue")) : esc(t("audit.due_7d_badge"))}</span>
              </button>`
            )
            .join("")
        : `<div class="empty-state">${esc(
            activeQueueView === "overdue"
              ? t("audit.overdue_empty")
              : activeQueueView === "upcoming"
              ? t("audit.upcoming_empty")
              : t("audit.followups_empty")
          )}</div>`;
    }
    const queueRemaining = Math.max(0, queueTotalCount - qLimit);
    const inboxLimit = state.auditInboxLimit || 25;
    const shownInbox = inbox.slice(0, inboxLimit);
    const inboxRemaining = Math.max(0, inbox.length - shownInbox.length);
    const decLimit = state.auditDecisionsLimit || 25;
    const shownDecisions = decisions.slice(0, decLimit);
    const decRemaining = Math.max(0, decisions.length - shownDecisions.length);
    const decisionHints = Array.from(
      new Set([
        ...(SNAP.decisions || []).slice(0, 40).map((d) => d.id),
        ...(SNAP.decisions || []).slice(0, 40).map((d) => d.epic_id),
      ])
    ).filter(Boolean);

    el.innerHTML = `
      <div class="toolbar">
        <div class="toolbar-group">
          <input type="search" id="auditSearch" value="${esc(state.auditQuery)}" placeholder="${esc(t("audit.search_placeholder"))}" style="min-width:240px">
          <select id="auditSortSel" aria-label="${esc(t("audit.sort_aria"))}">
            <option value="newest" ${state.auditSort === "newest" ? "selected" : ""}>${esc(t("audit.sort_newest"))}</option>
            <option value="oldest" ${state.auditSort === "oldest" ? "selected" : ""}>${esc(t("audit.sort_oldest"))}</option>
            <option value="epic" ${state.auditSort === "epic" ? "selected" : ""}>${esc(t("audit.sort_by_epic"))}</option>
            <option value="standing" ${state.auditSort === "standing" ? "selected" : ""}>${esc(t("audit.sort_standing"))}</option>
          </select>
        </div>
        <div class="toolbar-group">
          <span class="pill">${esc(t("audit.decisions_count", { count: decisions.length }))}</span>
          <button type="button" class="pill ${stale.length ? "pill-danger" : "pill-ready"}" data-audit-qview="stale" style="cursor:pointer">${esc(t("audit.stale_evidence_count", { count: stale.length }))}</button>
          <button type="button" class="pill" data-audit-qview="awaiting" style="cursor:pointer">${esc(t("audit.awaiting_owner_count", { count: awaiting.length }))}</button>
          <span class="pill">${esc(t("audit.pending_inbox_count", { count: inbox.filter((e) => e.status === "pending").length }))}</span>
          <span class="pill">${esc(t("audit.parse_errors_count", { count: errors.length }))}</span>
        </div>
      </div>

      ${
        errors.length
          ? `<div class="panel" data-collapse-key="audit:parse_errors" style="border-color:var(--danger);margin-bottom:16px">
              <h2 class="section-heading" style="color:var(--danger)">${esc(t("audit.parse_warnings_heading", { count: errors.length }))}</h2>
              <ul>${errors.map((err) => `<li><code>${esc(err)}</code></li>`).join("")}</ul>
            </div>`
          : ""
      }

      <div id="auditWakeTriggersHost"></div>

      ${
        inbox.length
          ? `<div class="panel" data-collapse-key="audit:owner_inbox" style="margin-bottom:16px">
              <h2 class="section-heading"><span>${esc(t("audit.owner_inbox"))} (<code>_eos/OWNER_INBOX.md</code>)</span><span class="pill">${inbox.length}</span></h2>
              <div class="list-stack">
                ${shownInbox
                  .map(
                    (e) => {
                      const linkedCard = e.card ? itemByUid(`${e.epic_id}/${e.card}`) : null;
                      const showWakeBtn = Boolean(linkedCard && (linkedCard.status === "deferred" || linkedCard.hold || getCardWakeTriggerInfo(linkedCard)) && !["done", "dropped", "moved"].includes(String(linkedCard.status || "").toLowerCase()));
                      return `<div class="list-row" data-open-owner-inbox="${esc(e.epic_id)}|${esc(e.id)}" title="${esc(t("overview.open_directive_title"))}">
                      <div>
                        <div class="list-row-title">
                          <span class="pill pill-mono">${esc(e.id)}</span>
                          <span class="pill ${e.status === "pending" ? "pill-held" : "pill-done"}">${esc(statusLabel(e.status))}</span>
                          <span class="pill">${esc(e.kind)}</span>
                          ${esc(e.epic_id)}${e.card ? "/" + esc(e.card) : ""}
                        </div>
                        <div class="list-row-meta">${esc(e.message)} · ${esc(e.created)}${e.acked_by ? " · " + esc(t("audit.acked_by_prefix", { actor: e.acked_by })) : ""}</div>
                      </div>
                      <span class="wake-triage-actions">
                        ${showWakeBtn ? `<button type="button" class="btn btn-sm btn-ok" data-wake-card="${esc(linkedCard.uid)}" ${RUNTIME.writable && RUNTIME.card_wake_api ? "" : `disabled title="${esc(t("wake.readonly_hint"))}"`}>⚡ ${esc(t("wake.wake_to_todo_btn"))}</button><button type="button" class="btn btn-sm" data-snooze-card="${esc(linkedCard.uid)}" ${RUNTIME.writable && RUNTIME.card_snooze_api ? "" : `disabled title="${esc(t("wake.readonly_hint"))}"`}>⏳ ${esc(t("wake.snooze_7d_btn"))}</button>` : ""}
                        ${
                          RUNTIME.writable && e.status === "pending"
                            ? `<button type="button" class="btn btn-sm" data-ack-inbox="${esc(e.epic_id)}|${esc(e.id)}">${esc(t("overview.ack_btn"))}</button>`
                            : ""
                        }
                      </span>
                    </div>`;
                    }
                  )
                  .join("")}
              </div>
              ${
                inboxRemaining > 0
                  ? `<div class="pane-load-more-bar">
                      <button type="button" class="btn btn-sm" id="auditInboxMoreBtn">${esc(t("epics.load_more", { count: inboxRemaining }))}</button>
                      <button type="button" class="btn btn-sm btn-quiet" id="auditInboxAllBtn">${esc(t("epics.show_all_count", { count: inbox.length }))}</button>
                    </div>`
                  : ""
              }
            </div>`
          : ""
      }

      <div class="panel" data-collapse-key="audit:rule_health" style="margin-bottom:16px">
        <div class="pane-header-bar">
          <h2 class="section-heading">
            <span>${esc(t("audit.rule_health"))} (<code>check-rules</code>)</span>
            ${(() => {
              const rep = state.rulesCheckReport;
              if (!rep) return state.rulesCheckLoading ? `<span class="pill">${esc(t("audit.scanning"))}</span>` : `<span class="pill">${esc(t("audit.not_scanned"))}</span>`;
              const cnt = rep.counts || {};
              const errN = Number(cnt.errors || 0);
              const warnN = Number(cnt.warnings || 0);
              const infoN = Number(cnt.info || 0);
              return [
                `<span class="pill ${errN > 0 ? "pill-danger" : warnN > 0 ? "pill-held" : "pill-ready"}">${errN > 0 ? esc(t("audit.errors_count", { count: errN })) : warnN > 0 ? esc(t("audit.warnings_count", { count: warnN })) : esc(t("audit.all_layers_healthy"))}</span>`,
                infoN > 0 ? `<span class="pill">${infoN} info</span>` : "",
                `<span class="pill">${esc(t("audit.scanned_files_epics", { files: (rep.scanned_files || []).length, epics: rep.epics_scanned || 0 }))}</span>`,
              ].filter(Boolean).join(" ");
            })()}
          </h2>
          ${
            RUNTIME.rules_check_api
              ? `<button type="button" class="btn btn-sm" id="refreshRulesCheckBtn" style="margin-left:auto" ${state.rulesCheckLoading ? "disabled" : ""}>${state.rulesCheckLoading ? esc(t("audit.scanning")) : `↻ ${esc(t("common.refresh"))}`}</button>`
              : `<span class="pill" style="margin-left:auto">${esc(t("audit.live_server_required"))}</span>`
          }
        </div>
        ${(() => {
          if (state.rulesCheckError) {
            return `<div style="font-size:12.5px;color:var(--danger)">${esc(state.rulesCheckError)}</div>`;
          }
          const rep = state.rulesCheckReport;
          const findings = (rep && Array.isArray(rep.findings)) ? rep.findings : [];
          return `<div class="rule-health-grid">
            ${getRuleLayersCatalog().map((grp) => {
              const layerFindings = findings.filter((f) => f.layer === grp.layer);
              const layerErrs = layerFindings.filter((f) => f.severity === "error").length;
              const layerWarns = layerFindings.filter((f) => f.severity === "warning").length;
              const layerPill = !rep
                ? '<span class="pill">—</span>'
                : layerErrs > 0
                ? `<span class="pill pill-danger">${esc(t("audit.layer_err_count", { count: layerErrs }))}</span>`
                : layerWarns > 0
                ? `<span class="pill pill-held">${esc(t("audit.layer_warn_count", { count: layerWarns }))}</span>`
                : `<span class="pill pill-ready">${esc(t("common.pass"))}</span>`;
              return `<div class="rule-layer-card">
                <div class="rule-layer-head">
                  <span>${esc(grp.title)}</span>
                  ${layerPill}
                </div>
                <div style="font-size:11.5px;color:var(--text-secondary)">${esc(grp.desc)}</div>
                ${grp.rules
                  .map((r) => {
                    const ruleFindings = findings.filter((f) => f.code === r.code);
                    const hasErr = ruleFindings.some((f) => f.severity === "error");
                    const hasWarn = ruleFindings.some((f) => f.severity === "warning");
                    const hasInfo = ruleFindings.some((f) => f.severity === "info");
                    const stPill = !rep
                      ? `<span class="pill">${esc(t("status.pending"))}</span>`
                      : hasErr
                      ? `<span class="pill pill-danger">${esc(t("audit.layer_err_count", { count: ruleFindings.length }))}</span>`
                      : hasWarn
                      ? `<span class="pill pill-held">${esc(t("audit.layer_warn_count", { count: ruleFindings.length }))}</span>`
                      : hasInfo
                      ? `<span class="pill">${ruleFindings.length} info</span>`
                      : `<span class="pill pill-ready">${esc(t("common.pass"))}</span>`;
                    return `<div class="rule-item-row">
                      <span><code style="font-weight:700">${esc(r.code)}</code> ${esc(r.title)}</span>
                      ${stPill}
                    </div>`;
                  })
                  .join("")}
                ${
                  layerFindings.length
                    ? layerFindings
                        .slice(0, 6)
                        .map(
                          (f) => `<div class="rule-finding-box">
                            <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin-bottom:3px">
                              <span class="pill ${f.severity === "error" ? "pill-danger" : f.severity === "warning" ? "pill-held" : "pill-mono"}">${esc(String(f.severity || "info").toUpperCase())}</span>
                              <code>${esc(f.code)}</code>
                              <code>${esc(f.file)}:${esc(String(f.line || 1))}</code>
                            </div>
                            <div style="font-weight:600">${esc(f.summary)}</div>
                            ${f.excerpt ? `<div style="font-size:11.5px;color:var(--text-secondary);margin-top:2px"><code>${esc(f.excerpt)}</code></div>` : ""}
                            ${f.recommendation ? `<div style="font-size:11.5px;color:var(--text-secondary);margin-top:3px">${esc(t("audit.fix_prefix"))} ${esc(f.recommendation)}</div>` : ""}
                          </div>`
                        )
                        .join("")
                    : ""
                }
              </div>`;
            }).join("")}
          </div>`;
        })()}
      </div>

      <div class="panel" data-collapse-key="audit:followups_queue" style="margin-bottom:16px">
        <div class="pane-header-bar">
          <h2 class="section-heading">${esc(t("audit.evidence_audit"))} &amp; ${esc(t("audit.followups_queue"))}</h2>
          <div class="segmented" role="group" aria-label="${esc(t("audit.filter_queue_aria"))}" style="margin-left:auto">
            <button type="button" data-audit-qview="all_followups" aria-pressed="${activeQueueView === "all_followups"}">${esc(t("audit.qview_all_followups", { count: followupsAll.length }))}</button>
            <button type="button" data-audit-qview="overdue" aria-pressed="${activeQueueView === "overdue"}">${esc(t("audit.qview_overdue", { count: followupsOverdue.length }))}</button>
            <button type="button" data-audit-qview="upcoming" aria-pressed="${activeQueueView === "upcoming"}">${esc(t("audit.qview_upcoming", { count: followupsUpcoming.length }))}</button>
            <button type="button" data-audit-qview="awaiting" aria-pressed="${activeQueueView === "awaiting"}">${esc(t("audit.qview_awaiting", { count: awaiting.length }))}</button>
            <button type="button" data-audit-qview="stale" aria-pressed="${activeQueueView === "stale"}">${esc(t("audit.qview_stale", { count: stale.length }))}</button>
          </div>
        </div>
        <div class="list-stack audit-scroll-list">
          ${queueRowsHtml}
        </div>
        ${
          queueRemaining > 0
            ? `<div class="pane-load-more-bar">
                <button type="button" class="btn btn-sm" id="auditQueueMoreBtn">${esc(t("epics.load_more", { count: queueRemaining }))}</button>
                <button type="button" class="btn btn-sm btn-quiet" id="auditQueueAllBtn">${esc(t("epics.show_all_count", { count: queueTotalCount }))}</button>
              </div>`
            : ""
        }
      </div>

      <div class="panel" data-collapse-key="audit:decisions_ledger">
        <div class="pane-header-bar">
          <h2 class="section-heading">${esc(t("audit.decisions_ledger_heading"))} <span class="pill">${decisions.length}</span></h2>
          <input type="search" id="auditDecisionsFilter" class="inline-typeahead" list="auditDecisionsHints" value="${esc(state.auditDecisionsQuery || "")}" placeholder="${esc(t("audit.decisions_filter_placeholder"))}" style="width:300px;margin-left:auto">
          <datalist id="auditDecisionsHints">
            ${decisionHints.map((h) => `<option value="${esc(h)}"></option>`).join("")}
          </datalist>
        </div>
        ${
          shownDecisions.length
            ? `<table class="data-table">
                <thead><tr><th>ID</th><th>${esc(t("common.epic"))}</th><th>${esc(t("audit.col_title_summary"))}</th><th>${esc(t("audit.col_flags_links"))}</th></tr></thead>
                <tbody>
                  ${shownDecisions
                    .map(
                      (d) => `<tr style="cursor:pointer" data-open-decision="${esc(d.uid)}">
                    <td>
                      <span class="pill pill-mono">${esc(d.id)}</span>
                      ${d.date ? `<div style="font-size:11px;color:var(--text-muted);margin-top:3px">${esc(d.date)}</div>` : ""}
                    </td>
                    <td><span class="pill pill-mono">${esc(d.epic_id)}</span></td>
                    <td><strong>${esc(d.title)}</strong><div style="font-size:12px;color:var(--text-secondary)">${esc(d.summary)}</div></td>
                    <td>
                      ${d.standing ? `<span class="pill pill-ready">${esc(t("common.standing"))}</span> ` : ""}
                      ${d.supersedes.length ? `<span class="pill">${esc(t("audit.supersedes_prefix", { ids: d.supersedes.join(", ") }))}</span> ` : ""}
                      ${d.cited_by.length ? `<span class="pill">${esc(t("audit.cited_by_count", { count: d.cited_by.length }))}</span>` : ""}
                    </td>
                  </tr>`
                    )
                    .join("")}
                </tbody>
              </table>
              ${
                decRemaining > 0
                  ? `<div class="pane-load-more-bar">
                      <button type="button" class="btn btn-sm" id="auditDecisionsMoreBtn">${esc(t("epics.load_more", { count: decRemaining }))}</button>
                      <button type="button" class="btn btn-sm btn-quiet" id="auditDecisionsAllBtn">${esc(t("epics.show_all_count", { count: decisions.length }))}</button>
                    </div>`
                  : ""
              }`
            : `<div class="empty-state">${esc(t("audit.decisions_empty"))}</div>`
        }
      </div>
    `;

    const refRulesBtn = document.getElementById("refreshRulesCheckBtn");
    if (refRulesBtn) {
      refRulesBtn.addEventListener("click", () => fetchRulesCheck(true));
    }
    const aInput = document.getElementById("auditSearch");
    const debouncedAuditSearch = debounce((val) => {
      state.auditQuery = val;
      state.auditDecisionsLimit = 25;
      state.auditQueueLimit = 25;
      renderAudit();
      const refreshed = document.getElementById("auditSearch");
      if (refreshed) {
        refreshed.focus();
        refreshed.setSelectionRange(refreshed.value.length, refreshed.value.length);
      }
    }, 120);
    aInput.addEventListener("input", (e) => {
      debouncedAuditSearch(e.target.value);
    });
    const decInput = document.getElementById("auditDecisionsFilter");
    if (decInput) {
      const debouncedDecFilter = debounce((val) => {
        state.auditDecisionsQuery = val;
        state.auditDecisionsLimit = 25;
        renderAudit();
        const refreshed = document.getElementById("auditDecisionsFilter");
        if (refreshed) {
          refreshed.focus();
          refreshed.setSelectionRange(refreshed.value.length, refreshed.value.length);
        }
      }, 110);
      decInput.addEventListener("input", (e) => debouncedDecFilter(e.target.value));
    }
    const aSort = document.getElementById("auditSortSel");
    if (aSort) {
      aSort.addEventListener("change", (e) => {
        state.auditSort = e.target.value;
        renderAudit();
      });
    }
    el.querySelectorAll("[data-audit-qview]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.auditQueueView = btn.dataset.auditQview;
        state.auditQueueLimit = 25;
        renderAudit();
      });
    });
    const decMore = document.getElementById("auditDecisionsMoreBtn");
    if (decMore) decMore.addEventListener("click", () => { state.auditDecisionsLimit = (state.auditDecisionsLimit || 25) + 25; renderAudit(); });
    const decAll = document.getElementById("auditDecisionsAllBtn");
    if (decAll) decAll.addEventListener("click", () => { state.auditDecisionsLimit = decisions.length; renderAudit(); });
    const qMore = document.getElementById("auditQueueMoreBtn");
    if (qMore) qMore.addEventListener("click", () => { state.auditQueueLimit = (state.auditQueueLimit || 25) + 25; renderAudit(); });
    const qAll = document.getElementById("auditQueueAllBtn");
    if (qAll) qAll.addEventListener("click", () => { state.auditQueueLimit = queueTotalCount; renderAudit(); });
    const inMore = document.getElementById("auditInboxMoreBtn");
    if (inMore) inMore.addEventListener("click", () => { state.auditInboxLimit = (state.auditInboxLimit || 25) + 25; renderAudit(); });
    const inAll = document.getElementById("auditInboxAllBtn");
    if (inAll) inAll.addEventListener("click", () => { state.auditInboxLimit = inbox.length; renderAudit(); });
    const auditWakeHost = document.getElementById("auditWakeTriggersHost");
    if (auditWakeHost) {
      mountWakeTriggersSection(auditWakeHost, { compact: false });
    }
    applyCollapsiblePanes(el);
  }

  // --- Tab 7: Unified Chronology Timeline & Perf-3 ---
  function normalizeTsToUtc(raw) {
    const s = String(raw || "").trim();
    if (!s) return "";
    if (/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z$/i.test(s)) {
      return s.replace(/z$/i, "Z");
    }
    if (/^\d{4}-\d{2}-\d{2}$/.test(s)) {
      return `${s}T00:00:00Z`;
    }
    const cleanEt = s.replace(/\s+(?:ET|EST|EDT)$/i, "");
    const m = cleanEt.match(/^(\d{4}-\d{2}-\d{2})[ T](\d{2}:\d{2})(?::(\d{2}))?$/);
    if (m && /\b(?:ET|EST|EDT)\b/i.test(s)) {
      const offset = /\bEDT\b/i.test(s) ? "-04:00" : "-05:00";
      const parsed = new Date(`${m[1]}T${m[2]}:${m[3] || "00"}${offset}`);
      if (!Number.isNaN(parsed.getTime())) return parsed.toISOString().replace(/\.\d{3}Z$/, "Z");
    }
    const parsed = new Date(s);
    if (!Number.isNaN(parsed.getTime())) {
      return parsed.toISOString().replace(/\.\d{3}Z$/, "Z");
    }
    return "";
  }

  function mergeChronologyEvents(snap, fetchedEvents) {
    const s = snap || SNAP || {};
    const byId = new Map();
    const putEvent = (ev) => {
      if (!ev || typeof ev !== "object") return;
      const tsUtc = String(ev.ts_utc || normalizeTsToUtc(ev.ts_raw || ev.ts || "") || "").trim();
      if (!tsUtc) return;
      const id = String(ev.id || `${ev.kind || "evt"}:${tsUtc}:${ev.title || ""}`);
      byId.set(id, { ...ev, id, ts_utc: tsUtc });
    };

    if (Array.isArray(fetchedEvents)) {
      fetchedEvents.forEach(putEvent);
    } else if (Array.isArray(s.chronology_static)) {
      s.chronology_static.forEach(putEvent);
    }

    const board = (s.board && typeof s.board === "object") ? s.board : {};
    (Array.isArray(board.messages) ? board.messages : []).forEach((msg) => {
      if (!msg) return;
      const tsRaw = String(msg.ts || "");
      const tsUtc = normalizeTsToUtc(tsRaw);
      if (!tsUtc) return;
      const kind = String(msg.kind || "note").trim().toLowerCase();
      putEvent({
        id: `board:${msg.id || ""}`,
        ts_raw: tsRaw,
        ts_utc: tsUtc,
        kind: `board_${kind}`,
        group: kind === "checkin" ? "pause" : "board",
        epic_id: String(msg.epic || ""),
        epic_title: "",
        stream_id: "",
        card_id: String(msg.card || ""),
        uid: msg.epic && msg.card ? `${msg.epic}/${msg.card}` : "",
        actor: String(msg.from_user || msg.from_agent || ""),
        title: `[${kind}] ${msg.from_agent || ""} -> ${msg.to || "@all"}`,
        summary: String(msg.message || ""),
        status: String(msg.approval_state || "approved"),
        rel_path: ".eos-board/messages.jsonl",
        private: false,
      });
    });

    const ctrl = (board.control && typeof board.control === "object") ? board.control : {};
    if (ctrl.paused_at) {
      const pUtc = normalizeTsToUtc(ctrl.paused_at);
      if (pUtc) {
        putEvent({
          id: `control:pause:${ctrl.control_id || pUtc}`,
          ts_raw: String(ctrl.paused_at),
          ts_utc: pUtc,
          kind: "pause",
          group: "pause",
          epic_id: "",
          epic_title: "",
          stream_id: "",
          card_id: "",
          uid: "",
          actor: String(ctrl.paused_by || ""),
          title: `Metaswarms Paused (epoch ${ctrl.pause_epoch || 0})`,
          summary: String(ctrl.reason || ""),
          status: "paused",
          rel_path: ".eos-board/control.json",
          private: false,
        });
      }
    }
    if (ctrl.resumed_at) {
      const rUtc = normalizeTsToUtc(ctrl.resumed_at);
      if (rUtc) {
        putEvent({
          id: `control:resume:${ctrl.control_id || rUtc}`,
          ts_raw: String(ctrl.resumed_at),
          ts_utc: rUtc,
          kind: "resume",
          group: "pause",
          epic_id: "",
          epic_title: "",
          stream_id: "",
          card_id: "",
          uid: "",
          actor: String(ctrl.resumed_by || ""),
          title: `Metaswarms Resumed (epoch ${ctrl.pause_epoch || 0})`,
          summary: String(ctrl.resume_message || ""),
          status: "resumed",
          rel_path: ".eos-board/control.json",
          private: false,
        });
      }
    }

    (Array.isArray(board.archives) ? board.archives : []).forEach((arc) => {
      if (!arc || typeof arc !== "object") return;
      const aRaw = String(arc.created_at || arc.last_ts || "");
      const aUtc = normalizeTsToUtc(aRaw);
      if (aUtc) {
        putEvent({
          id: `archive:${arc.id || ""}`,
          ts_raw: aRaw,
          ts_utc: aUtc,
          kind: "board_archive",
          group: "checkpoints",
          epic_id: String(arc.epic || ""),
          epic_title: "",
          stream_id: "",
          card_id: "",
          uid: "",
          actor: String(arc.archived_by || ""),
          title: `Board Archive ${arc.id || ""} (${arc.count || 0} messages)`,
          summary: String(arc.reason || ""),
          status: "archived",
          rel_path: `.eos-board/${arc.file || "archive/index.json"}`,
          private: false,
        });
      }
    });

    const out = Array.from(byId.values());
    out.sort((a, b) => {
      const ta = String(a.ts_utc || "");
      const tb = String(b.ts_utc || "");
      if (ta !== tb) return tb.localeCompare(ta);
      return String(b.id || "").localeCompare(String(a.id || ""));
    });
    return out;
  }

  function getFilteredChronologyEvents(snapOverride) {
    const merged = mergeChronologyEvents(snapOverride || SNAP, state.chronologyEvents);
    const q = (state.chronologyQuery || state.globalQuery || "").trim();
    let cutoffMs = 0;
    if (state.chronologyWindow === "24h") cutoffMs = Date.now() - 86400 * 1000;
    else if (state.chronologyWindow === "7d") cutoffMs = Date.now() - 7 * 86400 * 1000;
    else if (state.chronologyWindow === "30d") cutoffMs = Date.now() - 30 * 86400 * 1000;

    const filtered = merged.filter((ev) => {
      if (state.chronologyGroup !== "all" && String(ev.group || "").toLowerCase() !== state.chronologyGroup) return false;
      if (state.chronologyEpic !== "all" && ev.epic_id !== state.chronologyEpic) return false;
      if (state.chronologyActor !== "all" && String(ev.actor || "").trim() !== state.chronologyActor) return false;
      if (cutoffMs > 0) {
        const ms = Date.parse(ev.ts_utc || "");
        if (Number.isNaN(ms) || ms < cutoffMs) return false;
      }
      if (q && !matchesQuery(`${ev.id} ${ev.kind} ${ev.epic_id} ${ev.card_id} ${ev.actor} ${ev.title} ${ev.summary} ${ev.rel_path}`, q)) {
        return false;
      }
      return true;
    });
    return { merged, filtered };
  }

  function renderChronology() {
    const el = document.getElementById("panel-chronology");
    if (!el) return;

    const curChronKey = `${(SNAP.meta && SNAP.meta.snapshot_hash) || ""}:${(SNAP.board && SNAP.board.board_hash) || ""}`;
    if (SNAP.meta && SNAP.meta.lite && RUNTIME.chronology_api && state.chronologyHash !== curChronKey && !state.chronologyLoading) {
      state.chronologyLoading = true;
      fetch(RUNTIME.chronology_api, { cache: "no-store" })
        .then((res) => res.json().then((d) => ({ res, d })))
        .then(({ res, d }) => {
          state.chronologyLoading = false;
          checkResponseBootAndCsrf(res, d);
          if (res.ok && d && Array.isArray(d.events)) {
            state.chronologyEvents = d.events;
            state.chronologyHash = curChronKey;
            if (state.tab === "chronology") renderChronology();
          }
        })
        .catch(() => {
          state.chronologyLoading = false;
        });
    }

    const { merged, filtered } = getFilteredChronologyEvents();
    const groupDefs = [
      { key: "all", label: t("chronology.filter_all") },
      { key: "cards", label: t("chronology.group_cards") },
      { key: "decisions", label: t("audit.decisions") },
      { key: "owner_inbox", label: t("audit.owner_inbox") },
      { key: "board", label: t("overview.btn_board") },
      { key: "pause", label: t("chronology.group_pause") },
      { key: "checkpoints", label: t("chronology.group_checkpoints") },
    ];
    const groupCounts = {};
    groupDefs.forEach((g) => (groupCounts[g.key] = g.key === "all" ? merged.length : 0));
    merged.forEach((ev) => {
      const k = String(ev.group || "").toLowerCase();
      if (k in groupCounts) groupCounts[k] += 1;
    });

    const epicsSet = Array.from(new Set(merged.map((e) => e.epic_id).filter(Boolean))).sort((a, b) => naturalCmp(b, a));
    const actorsSet = Array.from(new Set(merged.map((e) => String(e.actor || "").trim()).filter(Boolean))).sort(naturalCmp);

    const shown = filtered.slice(0, state.chronologyLimit);
    const remaining = Math.max(0, filtered.length - shown.length);

    // Day-group visible events
    const days = [];
    const byDay = new Map();
    shown.forEach((ev) => {
      const day = String(ev.ts_utc || "").slice(0, 10) || t("chronology.unknown_date");
      if (!byDay.has(day)) {
        const list = [];
        byDay.set(day, list);
        days.push([day, list]);
      }
      byDay.get(day).push(ev);
    });

    const timelineHtml = state.chronologyLoading && !merged.length
      ? `<div class="panel empty-state">${esc(t("chronology.loading"))}</div>`
      : days.length
      ? `<div class="chronology-rail">
          ${days
            .map(
              ([day, evs]) => `<div class="chronology-day-group" data-collapse-key="chronology:day:${esc(day)}">
                <div class="chronology-day-head">
                  <span>${esc(day)} <span style="font-weight:400;font-size:12px;color:var(--text-muted)">(UTC)</span></span>
                  <span class="pill">${esc(t("chronology.events_count", { count: evs.length }))}</span>
                </div>
                <div class="chronology-events">
                  ${evs
                    .map((ev) => {
                      const grp = String(ev.group || "cards").toLowerCase();
                      const timeStr = String(ev.ts_utc || "").slice(11, 19);
                      const rawDecisionRef = String(ev.id || "").replace(/^decision:/, "");
                      const decUid = ev.uid || (rawDecisionRef.includes("/") ? rawDecisionRef : `${ev.epic_id}/${rawDecisionRef}`);
                      const openCardBtn = ev.uid && itemByUid(ev.uid)
                        ? `<button type="button" class="btn btn-sm" data-open-item="${esc(ev.uid)}">${esc(t("board.open_card_btn", { card: ev.card_id || t("common.card") }))}</button>`
                        : ev.kind === "decision" && decUid && decisionByUid(decUid)
                        ? `<button type="button" class="btn btn-sm" data-open-decision="${esc(decUid)}">${esc(t("modules.theory.open_decision"))}</button>`
                        : ev.epic_id
                        ? `<button type="button" class="btn btn-sm" data-jump-epic="${esc(ev.epic_id)}">${esc(ev.epic_id)}</button>`
                        : "";
                      return `<div class="chronology-event">
                        <span class="chronology-dot dot-${esc(grp)}" aria-hidden="true"></span>
                        <div class="chronology-event-head">
                          <div class="chronology-event-meta">
                            <span class="pill pill-mono">${esc(timeStr ? `${timeStr} UTC` : ev.ts_utc)}</span>
                            <span class="pill">${esc(ev.kind || grp)}</span>
                            ${ev.epic_id ? `<span class="pill pill-mono">${esc(ev.epic_id)}</span>` : ""}
                            ${ev.actor ? `<span class="pill">@${esc(ev.actor)}</span>` : ""}
                            <strong>${esc(ev.title || "")}</strong>
                          </div>
                          ${openCardBtn}
                        </div>
                        ${ev.summary ? `<div class="chronology-event-summary">${esc(ev.summary)}</div>` : ""}
                      </div>`;
                    })
                    .join("")}
                </div>
              </div>`
            )
            .join("")}
          ${
            remaining > 0
              ? `<div class="pane-load-more-bar">
                  <button type="button" class="btn btn-sm" id="chronologyShowMoreBtn">${esc(t("chronology.load_40_more", { count: remaining }))}</button>
                  <button type="button" class="btn btn-sm btn-quiet" id="chronologyShowAllBtn">${esc(t("epics.show_all_count", { count: filtered.length }))}</button>
                </div>`
              : ""
          }
        </div>`
      : `<div class="panel empty-state">${esc(merged.length ? t("chronology.empty_filtered") : t("chronology.empty"))}</div>`;

    const chronHints = Array.from(
      new Set([
        ...epicsSet.slice(0, 20),
        ...actorsSet.slice(0, 20),
        ...Array.from(new Set(merged.map((e) => e.card_id).filter(Boolean))).slice(0, 20),
      ])
    );

    el.innerHTML = `
      <div class="toolbar">
        <div class="toolbar-group">
          <input type="search" id="chronologySearchInput" class="inline-typeahead" list="chronologySearchHints" value="${esc(state.chronologyQuery)}" placeholder="${esc(t("chronology.search_placeholder"))}" style="width:270px">
          <datalist id="chronologySearchHints">
            ${chronHints.map((h) => `<option value="${esc(h)}"></option>`).join("")}
          </datalist>
          <select id="chronologyEpicSel" aria-label="${esc(t("chronology.filter_epic_aria"))}">
            <option value="all">${esc(t("kanban.all_epics_opt", { count: epicsSet.length }))}</option>
            ${epicsSet.map((ep) => `<option value="${esc(ep)}" ${state.chronologyEpic === ep ? "selected" : ""}>${esc(ep)}</option>`).join("")}
          </select>
          <select id="chronologyActorSel" aria-label="${esc(t("chronology.filter_actor_aria"))}">
            <option value="all">${esc(t("chronology.all_actors_opt", { count: actorsSet.length }))}</option>
            ${actorsSet.map((ac) => `<option value="${esc(ac)}" ${state.chronologyActor === ac ? "selected" : ""}>@${esc(ac)}</option>`).join("")}
          </select>
          <select id="chronologyWindowSel" aria-label="${esc(t("chronology.filter_window_aria"))}">
            <option value="all" ${state.chronologyWindow === "all" ? "selected" : ""}>${esc(t("chronology.window_all"))}</option>
            <option value="24h" ${state.chronologyWindow === "24h" ? "selected" : ""}>${esc(t("chronology.window_24h"))}</option>
            <option value="7d" ${state.chronologyWindow === "7d" ? "selected" : ""}>${esc(t("chronology.window_7d"))}</option>
            <option value="30d" ${state.chronologyWindow === "30d" ? "selected" : ""}>${esc(t("chronology.window_30d"))}</option>
          </select>
        </div>
        <div class="toolbar-group">
          <button type="button" class="btn btn-sm" id="chronExportJsonBtn">${esc(t("export.json"))}</button>
          <button type="button" class="btn btn-sm" id="chronExportMdBtn">${esc(t("export.markdown"))}</button>
          <span class="pill">${esc(t("chronology.events_count", { count: filtered.length }))}</span>
        </div>
      </div>
      <div class="chip-bar" role="group" aria-label="${esc(t("chronology.categories_aria"))}">
        ${groupDefs
          .map(
            (g) =>
              `<button type="button" class="filter-chip" data-chron-group="${esc(g.key)}" aria-pressed="${state.chronologyGroup === g.key ? "true" : "false"}">${esc(g.label)} <span class="tab-count">${groupCounts[g.key] || 0}</span></button>`
          )
          .join("")}
      </div>
      ${timelineHtml}
    `;

    const cSearch = document.getElementById("chronologySearchInput");
    if (cSearch) {
      const debouncedChronSearch = debounce((val) => {
        state.chronologyQuery = val;
        state.chronologyLimit = 40;
        renderChronology();
        const refreshed = document.getElementById("chronologySearchInput");
        if (refreshed) {
          refreshed.focus();
          refreshed.setSelectionRange(refreshed.value.length, refreshed.value.length);
        }
      }, 120);
      cSearch.addEventListener("input", (e) => debouncedChronSearch(e.target.value));
    }
    const cEpic = document.getElementById("chronologyEpicSel");
    if (cEpic) {
      cEpic.addEventListener("change", (e) => {
        state.chronologyEpic = e.target.value;
        state.chronologyLimit = 40;
        renderChronology();
      });
    }
    const cActor = document.getElementById("chronologyActorSel");
    if (cActor) {
      cActor.addEventListener("change", (e) => {
        state.chronologyActor = e.target.value;
        state.chronologyLimit = 40;
        renderChronology();
      });
    }
    const cWin = document.getElementById("chronologyWindowSel");
    if (cWin) {
      cWin.addEventListener("change", (e) => {
        state.chronologyWindow = e.target.value;
        state.chronologyLimit = 40;
        renderChronology();
      });
    }
    el.querySelectorAll("[data-chron-group]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.chronologyGroup = btn.dataset.chronGroup;
        state.chronologyLimit = 40;
        renderChronology();
      });
    });
    const moreBtn = document.getElementById("chronologyShowMoreBtn");
    if (moreBtn) {
      moreBtn.addEventListener("click", () => {
        state.chronologyLimit = (state.chronologyLimit || 40) + 40;
        renderChronology();
      });
    }
    const allBtn = document.getElementById("chronologyShowAllBtn");
    if (allBtn) {
      allBtn.addEventListener("click", () => {
        state.chronologyLimit = filtered.length;
        renderChronology();
      });
    }
    const expJsonBtn = document.getElementById("chronExportJsonBtn");
    if (expJsonBtn) expJsonBtn.addEventListener("click", () => exportTabJson("chronology"));
    const expMdBtn = document.getElementById("chronExportMdBtn");
    if (expMdBtn) expMdBtn.addEventListener("click", () => exportTabMarkdown("chronology"));
    applyCollapsiblePanes(el);
  }

  // --- S2-02 Zero-CDN Screenshot Copy & Uniform Export Engine ---
  function buildTabExportPayload(tabName, snapOverride) {
    const s = snapOverride || SNAP || {};
    const m = s.meta || {};
    const repoId = String(m.repo_id || "eos");
    const tab = String(tabName || state.tab || "overview");
    const q = (state.globalQuery || "").trim();
    let activeFilters = { globalQuery: q };
    let data = {};

    if (tab === "overview") {
      data = {
        counts: m.counts || {},
        streams: s.streams || [],
        epics_count: (s.epics || []).length,
        open_bugs: (s.items || []).filter((i) => i.item_kind === "card" && i.is_bug && !["done", "moved", "dropped"].includes(i.status)),
        claimed_cards: (s.items || []).filter((i) => i.item_kind === "card" && i.claimed),
        awaiting_owner: (s.audit && s.audit.awaiting_owner) || [],
        pending_inbox: (s.owner_inbox || []).filter((e) => e.status === "pending"),
      };
    } else if (tab === "kanban") {
      activeFilters = {
        ...activeFilters,
        mode: state.kanbanMode,
        stream: state.kanbanStream,
        epic: state.kanbanEpic,
        tag: state.kanbanTag,
        quickFilter: state.kanbanQuickFilter,
        hideDone: state.kanbanHideDone,
      };
      const items = (s.items || []).filter((it) => {
        if (state.kanbanStream !== "all" && it.stream_id !== state.kanbanStream) return false;
        if (state.kanbanEpic !== "all" && it.epic_id !== state.kanbanEpic) return false;
        if (state.kanbanTag !== "all" && !(it.tags || []).includes(state.kanbanTag)) return false;
        if (state.kanbanHideDone && ["done", "moved", "dropped"].includes(it.status)) return false;
        if (state.kanbanQuickFilter === "open" && ["done", "moved", "dropped"].includes(it.status)) return false;
        if (state.kanbanQuickFilter === "claimed" && !it.claimed) return false;
        if (state.kanbanQuickFilter === "ready" && it.effective_status !== "ready") return false;
        if (state.kanbanQuickFilter === "bugs" && (!it.is_bug || ["done", "moved", "dropped"].includes(it.status))) return false;
        if (state.kanbanQuickFilter === "blocked" && it.effective_status !== "blocked") return false;
        return true;
      });
      data = { count: items.length, items };
    } else if (tab === "epics") {
      activeFilters = {
        ...activeFilters,
        selectedEpicId: state.selectedEpicId,
        epicSort: state.epicSort,
        epicStatusFilter: state.epicStatusFilter || "all",
      };
      const filteredEpics = (s.epics || []).filter((e) => epicMatchesStatusFilter(e, state.epicStatusFilter || "all"));
      const selected = filteredEpics.find((e) => e.id === state.selectedEpicId) || filteredEpics[0] || null;
      data = {
        epics: filteredEpics,
        selected_epic: selected,
        selected_epic_cards: selected ? (s.items || []).filter((i) => i.epic_id === selected.id) : [],
      };
    } else if (tab === "graphs") {
      if (state.graphsMode === "knowledge") {
        activeFilters = { ...activeFilters, submode: "knowledge", kgKind: state.kgKind, kgStream: state.kgStream, kgStaleOnly: state.kgStaleOnly, kgQuery: state.kgQuery };
        data = { submode: "knowledge", nodes: (s.knowledge && s.knowledge.nodes) || [], edges: (s.knowledge && s.knowledge.edges) || [] };
      } else {
        activeFilters = { ...activeFilters, submode: "dag", dagEpic: state.dagEpic, dagLayout: state.dagLayout, showRelated: state.dagShowRelated };
        const nodes = ((s.dag && s.dag.nodes) || []).filter((n) => !state.dagEpic || state.dagEpic === "all" || n.epic_id === state.dagEpic);
        const nSet = new Set(nodes.map((n) => n.uid));
        const edges = ((s.dag && s.dag.edges) || []).filter((e) => nSet.has(e.from) && nSet.has(e.to));
        data = { submode: "dag", nodes, edges };
      }
    } else if (tab === "dag") {
      activeFilters = { ...activeFilters, dagEpic: state.dagEpic, dagLayout: state.dagLayout, showRelated: state.dagShowRelated };
      const nodes = ((s.dag && s.dag.nodes) || []).filter((n) => !state.dagEpic || state.dagEpic === "all" || n.epic_id === state.dagEpic);
      const nSet = new Set(nodes.map((n) => n.uid));
      const edges = ((s.dag && s.dag.edges) || []).filter((e) => nSet.has(e.from) && nSet.has(e.to));
      data = { nodes, edges };
    } else if (tab === "knowledge") {
      activeFilters = { ...activeFilters, kgKind: state.kgKind, kgStream: state.kgStream, kgStaleOnly: state.kgStaleOnly, kgQuery: state.kgQuery };
      data = { nodes: (s.knowledge && s.knowledge.nodes) || [], edges: (s.knowledge && s.knowledge.edges) || [] };
    } else if (tab === "module") {
      const mod = state.activeModule || getEnabledModules()[0] || "module";
      activeFilters = { ...activeFilters, module: mod };
      data = (s.modules && s.modules[mod]) || (mod === "theory" ? s.reasoning : null) || {};
    } else if (tab === "audit") {
      activeFilters = { ...activeFilters, auditSort: state.auditSort, auditQueueView: state.auditQueueView, auditQuery: state.auditQuery };
      data = {
        decisions: s.decisions || [],
        owner_inbox: s.owner_inbox || [],
        audit: s.audit || {},
      };
    } else if (tab === "chronology") {
      activeFilters = {
        ...activeFilters,
        group: state.chronologyGroup,
        epic: state.chronologyEpic,
        actor: state.chronologyActor,
        window: state.chronologyWindow,
        query: state.chronologyQuery,
      };
      const { filtered } = getFilteredChronologyEvents(s);
      data = { total: filtered.length, events: filtered };
    } else if (tab === "board") {
      activeFilters = { ...activeFilters, kind: state.boardKindFilter, agentOnly: state.boardAgentOnly };
      const b = s.board || {};
      data = {
        control: b.control || {},
        presence: b.presence || [],
        reservations: b.reservations || [],
        messages: b.messages || [],
        human_attention_items: b.human_attention_items || [],
        unread_human_count: b.unread_human_count || 0,
        moderation_queue: b.moderation_queue || [],
      };
    } else if (tab === "finops") {
      activeFilters = { ...activeFilters, epic: state.finopsEpicFilter || "all" };
      const lb = state.finopsData || {};
      data = {
        summary: lb.summary || {},
        rows: lb.rows || [],
        by_stage: lb.by_stage || [],
        pricing_status: lb.pricing_status || {},
      };
    } else if (tab === "reasoning") {
      data = s.reasoning || {};
    } else {
      data = s;
    }

    return {
      schema_version: 1,
      exported_at: new Date().toISOString(),
      repo_id: repoId,
      tab,
      active_filters: activeFilters,
      data,
    };
  }

  function buildTabExportMarkdown(payload) {
    const p = payload || buildTabExportPayload(state.tab);
    const lines = [
      `# ${t("export.md_heading", { tab: p.tab })}`,
      "",
      `- **${t("export.md_repo")}:** \`${p.repo_id}\``,
      `- **${t("export.md_exported_utc")}:** ${p.exported_at}`,
      `- **${t("export.md_schema_version")}:** ${p.schema_version}`,
      "",
    ];
    const d = p.data || {};
    if (p.tab === "chronology" && Array.isArray(d.events)) {
      lines.push(`## ${t("export.md_events")} (${d.events.length})`, "");
      d.events.forEach((ev) => {
        lines.push(`- **${ev.ts_utc}** \`[${ev.kind}]\` ${ev.epic_id ? `\`${ev.epic_id}\` ` : ""}${ev.actor ? `(@${ev.actor}) ` : ""}${ev.title}${ev.summary ? ` — ${ev.summary}` : ""}`);
      });
    } else if (p.tab === "kanban" && Array.isArray(d.items)) {
      lines.push(`## ${t("export.md_cards")} (${d.items.length})`, "");
      d.items.forEach((it) => {
        lines.push(`- \`${it.uid || it.id}\` [${it.effective_status || it.status}] ${it.title}${it.claimed_by ? ` *(${t("export.md_claimed_by", { actor: it.claimed_by })})*` : ""}`);
      });
    } else if (p.tab === "board") {
      lines.push(`## ${t("board.active_sessions")} (${(d.presence || []).length})`, "");
      (d.presence || []).forEach((pr) => lines.push(`- **${pr.agent}** (${pr.role}) · ${pr.card || "idle"}`));
      lines.push("", `## ${t("export.md_messages")} (${(d.messages || []).length})`, "");
      (d.messages || []).forEach((m) => lines.push(`- **${m.ts}** \`${m.kind || "note"}\` **${m.from_agent}** → ${m.to || "@all"}: ${m.message}`));
    } else if (p.tab === "audit") {
      lines.push(`## ${t("audit.decisions")} (${(d.decisions || []).length})`, "");
      (d.decisions || []).forEach((dec) => lines.push(`- \`${dec.id}\` (${dec.epic_id}) — **${dec.title}**: ${dec.summary || ""}`));
    } else if (p.tab === "finops") {
      lines.push(`## ${t("finops.title")}`, "");
      const rows = Array.isArray(d.rows) ? d.rows : [];
      rows.forEach((r) => {
        lines.push(`- \`${r.tool}/${r.model}\`: ${r.verified_cards || 0} ${t("finops.col_verified_cards")}, ${formatFinopsUsd(r.cost_per_verified_card_usd)}/card`);
      });
    } else {
      lines.push("```json", JSON.stringify(d, null, 2), "```");
    }
    return lines.join("\n") + "\n";
  }

  function downloadBlob(blob, filename) {
    if (!_HAS_DOCUMENT) return;
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 4000);
  }

  function downloadTextFile(text, filename, mime) {
    const blob = new Blob([text], { type: mime || "text/plain;charset=utf-8" });
    downloadBlob(blob, filename);
  }

  function exportTabJson(tabName) {
    const payload = buildTabExportPayload(tabName || state.tab);
    const fname = `eos-${payload.repo_id || "repo"}-${payload.tab}.json`;
    downloadTextFile(JSON.stringify(payload, null, 2), fname, "application/json;charset=utf-8");
    showToast(t("export.exported_file", { file: fname }), "ok");
  }

  function exportTabMarkdown(tabName) {
    const payload = buildTabExportPayload(tabName || state.tab);
    const md = buildTabExportMarkdown(payload);
    const fname = `eos-${payload.repo_id || "repo"}-${payload.tab}.md`;
    downloadTextFile(md, fname, "text/markdown;charset=utf-8");
    showToast(t("export.exported_file", { file: fname }), "ok");
  }

  function exportFullSnapshotJson() {
    const repoId = (SNAP.meta && SNAP.meta.repo_id) || "repo";
    const fname = `eos-${repoId}-snapshot.json`;
    downloadTextFile(JSON.stringify(SNAP, null, 2), fname, "application/json;charset=utf-8");
    showToast(t("export.exported_file", { file: fname }), "ok");
  }

  function parseCssColorToRgb(rawColor) {
    const s = String(rawColor || "").trim();
    if (!s) return null;
    if (s === "transparent") return [0, 0, 0, 0];
    if (s === "white") return [255, 255, 255, 1];
    if (s === "black") return [0, 0, 0, 1];
    const hex = s.match(/^#([0-9a-f]{3,8})$/i);
    if (hex) {
      const h = hex[1];
      if (h.length === 3) {
        return [parseInt(h[0] + h[0], 16), parseInt(h[1] + h[1], 16), parseInt(h[2] + h[2], 16), 1];
      }
      if (h.length === 6) {
        return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16), 1];
      }
    }
    const rgb = s.match(/^rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)(?:[,/\s]+([\d.]+%?))?\s*\)$/i);
    if (rgb) {
      let a = 1;
      if (rgb[4]) {
        a = rgb[4].endsWith("%") ? parseFloat(rgb[4]) / 100 : parseFloat(rgb[4]);
      }
      return [Math.round(Number(rgb[1])), Math.round(Number(rgb[2])), Math.round(Number(rgb[3])), Number.isFinite(a) ? a : 1];
    }
    return null;
  }

  function resolveCssVarsInString(str, varsMap) {
    let out = String(str || "");
    for (let pass = 0; pass < 3; pass += 1) {
      const next = out.replace(/var\(\s*(--[A-Za-z0-9_-]+)\s*(?:,\s*([^)]+))?\)/g, (_m, name, fb) => {
        const val = varsMap && varsMap[name];
        if (val && String(val).trim()) return String(val).trim();
        return fb ? String(fb).trim() : _m;
      });
      if (next === out) break;
      out = next;
    }
    return out;
  }

  function resolveCssColorMix(expr, varsMap) {
    let out = resolveCssVarsInString(expr, varsMap);
    out = out.replace(/color-mix\(\s*in\s+srgb\s*,\s*([^,)]+?)\s+([\d.]+)%\s*,\s*([^)]+?)\s*\)/gi, (_m, c1Raw, pctRaw, c2Raw) => {
      const p1 = Math.max(0, Math.min(100, parseFloat(pctRaw))) / 100;
      const p2 = 1 - p1;
      const rgb1 = parseCssColorToRgb(c1Raw.trim());
      const rgb2 = parseCssColorToRgb(c2Raw.trim());
      if (!rgb1 || !rgb2) return c1Raw.trim();
      const r = Math.round(rgb1[0] * p1 + rgb2[0] * p2);
      const g = Math.round(rgb1[1] * p1 + rgb2[1] * p2);
      const b = Math.round(rgb1[2] * p1 + rgb2[2] * p2);
      const a = +(rgb1[3] * p1 + rgb2[3] * p2).toFixed(3);
      return a < 1 ? `rgba(${r}, ${g}, ${b}, ${a})` : `rgb(${r}, ${g}, ${b})`;
    });
    return out;
  }

  function resolveThemeVarsMap() {
    const varsMap = {
      "--bg-page": "#f4f6fa",
      "--bg-surface": "#ffffff",
      "--bg-elevated": "#f8fafc",
      "--bg-subtle": "#eef2f7",
      "--text-primary": "#0f172a",
      "--text-secondary": "#475569",
      "--text-muted": "#64748b",
      "--border": "#dce3ee",
      "--border-strong": "#cbd5e1",
      "--accent": "#2563eb",
      "--accent-soft": "#e8f0fe",
      "--ok": "#059669",
      "--warn": "#d97706",
      "--danger": "#dc2626",
      "--purple": "#7c3aed",
      "--claimed": "#0284c7",
      "--actor-0": "#1d4ed8",
      "--actor-1": "#047857",
      "--actor-2": "#6d28d9",
      "--actor-3": "#b45309",
      "--actor-4": "#be185d",
      "--actor-5": "#0e7490",
      "--actor-6": "#c2410c",
      "--actor-7": "#4338ca",
      "--font-sans": "-apple-system, BlinkMacSystemFont, Segoe UI, Inter, Roboto, sans-serif",
      "--font-mono": "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace",
    };
    if (!_HAS_DOCUMENT || typeof getComputedStyle !== "function") return varsMap;
    const cs = getComputedStyle(document.documentElement);
    Object.keys(varsMap).forEach((k) => {
      const v = cs.getPropertyValue(k);
      if (v && v.trim()) varsMap[k] = v.trim();
    });
    return varsMap;
  }

  function resolveSvgCssVars(svgEl, opts) {
    const options = opts || {};
    const varsMap = options.varsMap || resolveThemeVarsMap();
    const clone = svgEl.cloneNode(true);
    const bgColor = resolveCssColorMix(options.bgColor || varsMap["--bg-surface"] || "#ffffff", varsMap);

    // Resolve var(--*) and color-mix(...) across all SVG attributes
    const walk = (node) => {
      if (node.nodeType !== 1) return;
      if (node.attributes) {
        for (let i = 0; i < node.attributes.length; i += 1) {
          const attr = node.attributes[i];
          if (attr.value && (attr.value.includes("var(") || attr.value.includes("color-mix("))) {
            attr.value = resolveCssColorMix(attr.value, varsMap);
          }
        }
      }
      for (let c = node.firstChild; c; c = c.nextSibling) walk(c);
    };
    walk(clone);

    const ns = "http://www.w3.org/2000/svg";
    clone.setAttribute("xmlns", ns);
    let defs = clone.querySelector("defs");
    if (!defs) {
      defs = document.createElementNS(ns, "defs");
      clone.insertBefore(defs, clone.firstChild);
    }
    const styleEl = document.createElementNS(ns, "style");
    const varDecls = Object.entries(varsMap).map(([k, v]) => `${k}:${v};`).join("");
    styleEl.textContent = `:root{${varDecls}} text{font-family:${varsMap["--font-sans"]};}`;
    defs.appendChild(styleEl);

    if (options.fullDagBounds) {
      const b = options.fullDagBounds;
      clone.setAttribute("viewBox", `${b.minX} ${b.minY} ${b.maxW} ${b.maxH}`);
      clone.setAttribute("width", String(b.maxW));
      clone.setAttribute("height", String(b.maxH));
      const vp = clone.querySelector("#dagViewport");
      if (vp) vp.setAttribute("transform", "translate(0,0) scale(1)");
    }

    const vb = (clone.getAttribute("viewBox") || "0 0 1200 620").trim().split(/\s+/).map(Number);
    const rx = Number.isFinite(vb[0]) ? vb[0] : 0;
    const ry = Number.isFinite(vb[1]) ? vb[1] : 0;
    const rw = Number.isFinite(vb[2]) && vb[2] > 0 ? vb[2] : 1200;
    const rh = Number.isFinite(vb[3]) && vb[3] > 0 ? vb[3] : 620;
    if (!clone.getAttribute("width")) clone.setAttribute("width", String(rw));
    if (!clone.getAttribute("height")) clone.setAttribute("height", String(rh));

    const bgRect = document.createElementNS(ns, "rect");
    bgRect.setAttribute("x", String(rx));
    bgRect.setAttribute("y", String(ry));
    bgRect.setAttribute("width", String(rw));
    bgRect.setAttribute("height", String(rh));
    bgRect.setAttribute("fill", bgColor);
    clone.insertBefore(bgRect, defs.nextSibling);
    return clone;
  }

  function stripDangerousHtmlFromString(html) {
    return String(html || "")
      .replace(/<script\b[^>]*>[\s\S]*?<\/script>/gi, "")
      .replace(/<script\b[^>]*\/>/gi, "")
      .replace(/\s+on[a-z]+\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+)/gi, "")
      .replace(/\s+(?:href|src|xlink:href)\s*=\s*(?:"\s*javascript:[^"]*"|'\s*javascript:[^']*')/gi, "");
  }

  function sanitizeCloneForForeignObject(rootEl) {
    if (!rootEl || typeof rootEl.querySelectorAll !== "function") return;
    rootEl.querySelectorAll("script").forEach((s) => s.remove());
    const all = [rootEl, ...Array.from(rootEl.querySelectorAll("*"))];
    all.forEach((node) => {
      if (!node.attributes) return;
      Array.from(node.attributes).forEach((attr) => {
        const nm = attr.name.toLowerCase();
        if (nm.startsWith("on")) {
          node.removeAttribute(attr.name);
        } else if ((nm === "href" || nm === "src" || nm === "xlink:href") && /^\s*javascript:/i.test(attr.value || "")) {
          node.removeAttribute(attr.name);
        }
      });
    });
  }

  function serializeHtmlToForeignObjectSvg(panelOrHtml, opts) {
    const options = opts || {};
    const varsMap = options.varsMap || resolveThemeVarsMap();
    const width = Math.max(320, Math.round(options.width || 1100));
    const height = Math.max(240, Math.round(options.height || 720));
    const bgColor = resolveCssColorMix(varsMap["--bg-page"] || "#f4f6fa", varsMap);
    const varRules = Object.entries(varsMap).map(([k, v]) => `${k}:${v};`).join("");

    // String-mode path (used cleanly in Node unit tests and non-DOM contexts)
    if (typeof panelOrHtml === "string" || !_HAS_DOCUMENT || typeof XMLSerializer === "undefined") {
      const cleanHtml = stripDangerousHtmlFromString(typeof panelOrHtml === "string" ? panelOrHtml : (panelOrHtml && panelOrHtml.innerHTML) || "");
      return (
        `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}">` +
        `<rect x="0" y="0" width="${width}" height="${height}" fill="${esc(bgColor)}" />` +
        `<foreignObject x="0" y="0" width="${width}" height="${height}">` +
        `<div xmlns="http://www.w3.org/1999/xhtml" style="width:${width}px;background:${esc(bgColor)};color:${esc(varsMap["--text-primary"])};font-family:${esc(varsMap["--font-sans"])};padding:16px">` +
        `<style>:root{${varRules}}*{box-sizing:border-box}</style>${cleanHtml}</div></foreignObject></svg>`
      );
    }

    const clone = panelOrHtml.cloneNode(true);
    // Sync live input/textarea/select states onto clone attributes
    const origInputs = panelOrHtml.querySelectorAll("input, textarea, select");
    const cloneInputs = clone.querySelectorAll("input, textarea, select");
    for (let i = 0; i < origInputs.length && i < cloneInputs.length; i += 1) {
      const o = origInputs[i];
      const c = cloneInputs[i];
      if (o.tagName === "TEXTAREA") {
        c.textContent = o.value;
      } else if (o.tagName === "SELECT") {
        Array.from(c.options || []).forEach((opt, idx) => {
          if (o.options[idx] && o.options[idx].selected) opt.setAttribute("selected", "selected");
          else opt.removeAttribute("selected");
        });
      } else if (o.type === "checkbox" || o.type === "radio") {
        if (o.checked) c.setAttribute("checked", "checked");
        else c.removeAttribute("checked");
      } else {
        c.setAttribute("value", o.value || "");
      }
    }
    sanitizeCloneForForeignObject(clone);

    const nsSvg = "http://www.w3.org/2000/svg";
    const nsHtml = "http://www.w3.org/1999/xhtml";
    const svg = document.createElementNS(nsSvg, "svg");
    svg.setAttribute("xmlns", nsSvg);
    svg.setAttribute("width", String(width));
    svg.setAttribute("height", String(height));
    svg.setAttribute("viewBox", `0 0 ${width} ${height}`);

    const bgRect = document.createElementNS(nsSvg, "rect");
    bgRect.setAttribute("x", "0");
    bgRect.setAttribute("y", "0");
    bgRect.setAttribute("width", String(width));
    bgRect.setAttribute("height", String(height));
    bgRect.setAttribute("fill", bgColor);
    svg.appendChild(bgRect);

    const fo = document.createElementNS(nsSvg, "foreignObject");
    fo.setAttribute("x", "0");
    fo.setAttribute("y", "0");
    fo.setAttribute("width", String(width));
    fo.setAttribute("height", String(height));

    const wrap = document.createElementNS(nsHtml, "div");
    wrap.setAttribute("xmlns", nsHtml);
    wrap.setAttribute("style", `width:${width}px;background:${bgColor};color:${varsMap["--text-primary"]};font-family:${varsMap["--font-sans"]};padding:16px;`);

    const styleNode = document.createElementNS(nsHtml, "style");
    const pageStyles = Array.from(document.querySelectorAll("head style"))
      .map((st) => st.textContent || "")
      .join("\n");
    styleNode.textContent = `:root{${varRules}}\n${resolveCssColorMix(pageStyles, varsMap)}`;
    wrap.appendChild(styleNode);
    wrap.appendChild(clone);
    fo.appendChild(wrap);
    svg.appendChild(fo);

    return stripDangerousHtmlFromString(new XMLSerializer().serializeToString(svg));
  }

  function rasterizeSvgStringToPngBlob(svgStr, width, height) {
    return new Promise((resolve, reject) => {
      const maxDim = 4096;
      const maxPixels = 16000000;
      let scale = 2;
      if (width * scale > maxDim || height * scale > maxDim) {
        scale = Math.min(scale, maxDim / Math.max(width, height));
      }
      if (width * scale * height * scale > maxPixels) {
        scale = Math.min(scale, Math.sqrt(maxPixels / (width * height)));
      }
      const outW = Math.max(1, Math.round(width * scale));
      const outH = Math.max(1, Math.round(height * scale));
      const svgBlob = new Blob([svgStr], { type: "image/svg+xml;charset=utf-8" });
      const url = URL.createObjectURL(svgBlob);
      const img = new Image();
      img.onload = () => {
        try {
          const canvas = document.createElement("canvas");
          canvas.width = outW;
          canvas.height = outH;
          const ctx = canvas.getContext("2d");
          ctx.drawImage(img, 0, 0, outW, outH);
          URL.revokeObjectURL(url);
          canvas.toBlob((blob) => {
            if (!blob || blob.size === 0) {
              reject(new Error("Empty PNG output"));
              return;
            }
            resolve(blob);
          }, "image/png");
        } catch (err) {
          URL.revokeObjectURL(url);
          reject(err);
        }
      };
      img.onerror = () => {
        URL.revokeObjectURL(url);
        reject(new Error("SVG image load failed"));
      };
      img.src = url;
    });
  }

  function getActiveGraphSvgElement() {
    if (state.tab === "graphs") {
      if (state.graphsMode === "knowledge") return document.querySelector("#panel-graphs .kg-graph-box svg");
      return document.getElementById("dagSvg");
    }
    if (state.tab === "dag") return document.getElementById("dagSvg");
    if (state.tab === "knowledge") return document.querySelector("#panel-knowledge .kg-graph-box svg");
    return null;
  }

  async function captureSvgElementToPngBlob(svgEl, opts) {
    const resolved = resolveSvgCssVars(svgEl, opts);
    const vb = (resolved.getAttribute("viewBox") || "0 0 1200 620").trim().split(/\s+/).map(Number);
    const w = Math.max(100, Math.round(vb[2] || 1200));
    const h = Math.max(100, Math.round(vb[3] || 620));
    const svgStr = new XMLSerializer().serializeToString(resolved);
    return await rasterizeSvgStringToPngBlob(svgStr, w, h);
  }

  function buildStandaloneTabHtml(tabName) {
    const panel = document.getElementById(`panel-${tabName}`);
    const varsMap = resolveThemeVarsMap();
    const varRules = Object.entries(varsMap).map(([k, v]) => `${k}:${v};`).join("");
    const pageStyles = Array.from(document.querySelectorAll("head style"))
      .map((st) => st.textContent || "")
      .join("\n");
    const clone = panel ? panel.cloneNode(true) : null;
    if (clone) sanitizeCloneForForeignObject(clone);
    const bodyHtml = clone ? clone.outerHTML : "<p>Empty panel</p>";
    const title = `${(SNAP.meta && SNAP.meta.repo_name) || "EOS"} — ${tabName}`;
    return `<!doctype html><html lang="en"><head><meta charset="utf-8"><title>${esc(title)}</title><style>:root{${varRules}}\n${pageStyles}</style></head><body style="padding:20px">${bodyHtml}</body></html>`;
  }

  function openTaintedScreenshotFallback(tabName) {
    showToast(
      t("export.tainted_canvas_toast"),
      "warn",
      {
        actionLabel: t("export.download_html_btn"),
        onAction: () => {
          const html = buildStandaloneTabHtml(tabName);
          const repoId = (SNAP.meta && SNAP.meta.repo_id) || "repo";
          downloadTextFile(html, `eos-${repoId}-${tabName}.html`, "text/html;charset=utf-8");
        },
      }
    );
    openInspector({
      title: t("export.fallback_modal_title", { tab: tabName }),
      badgesHtml: `<span class="pill pill-held">${esc(t("export.fallback_badge"))}</span>`,
      bodyHtml: `
        <p style="margin-top:0;font-size:13px;color:var(--text-secondary)">
          ${esc(t("export.fallback_modal_desc"))}
        </p>
        <div style="display:flex;gap:10px;flex-wrap:wrap">
          <button type="button" class="btn btn-primary" id="taintedPrintBtn">🖨 ${esc(t("export.print_save_pdf"))}</button>
          <button type="button" class="btn" id="taintedHtmlBtn">⬇ ${esc(t("export.download_standalone_html"))}</button>
        </div>
      `,
    });
    const pBtn = document.getElementById("taintedPrintBtn");
    if (pBtn) pBtn.addEventListener("click", () => { inspectorDialog.close(); window.print(); });
    const hBtn = document.getElementById("taintedHtmlBtn");
    if (hBtn) {
      hBtn.addEventListener("click", () => {
        const html = buildStandaloneTabHtml(tabName);
        const repoId = (SNAP.meta && SNAP.meta.repo_id) || "repo";
        downloadTextFile(html, `eos-${repoId}-${tabName}.html`, "text/html;charset=utf-8");
        inspectorDialog.close();
      });
    }
  }

  async function captureActiveTabPngBlob(opts) {
    const options = opts || {};
    const tab = state.tab || "overview";
    const isDagGraph = tab === "dag" || (tab === "graphs" && state.graphsMode !== "knowledge");
    const isKgGraph = tab === "knowledge" || (tab === "graphs" && state.graphsMode === "knowledge");
    const svgEl = getActiveGraphSvgElement();
    if (svgEl && (options.fullGraph || isDagGraph || isKgGraph)) {
      let fullDagBounds = null;
      if (options.fullGraph && isDagGraph) {
        const nodes = (SNAP.dag && SNAP.dag.nodes) || [];
        fullDagBounds = { minX: 0, minY: 0, maxW: Math.max(1200, nodes.length * 60), maxH: Math.max(700, nodes.length * 36) };
        const vp = svgEl.querySelector("#dagViewport");
        if (vp && typeof vp.getBBox === "function") {
          try {
            const bb = vp.getBBox();
            if (bb.width > 0 && bb.height > 0) {
              fullDagBounds = {
                minX: Math.floor(bb.x - 24),
                minY: Math.floor(bb.y - 24),
                maxW: Math.ceil(bb.width + 48),
                maxH: Math.ceil(bb.height + 48),
              };
            }
          } catch (e) {}
        }
      }
      return await captureSvgElementToPngBlob(svgEl, { fullDagBounds });
    }
    const panel = document.getElementById(`panel-${tab}`);
    if (!panel) throw new Error("Active tab panel not found");
    const w = Math.max(360, Math.min(1600, Math.round(panel.scrollWidth || panel.clientWidth || 1100)));
    const h = Math.max(260, Math.min(2400, Math.round(panel.scrollHeight || panel.clientHeight || 720)));
    const svgStr = serializeHtmlToForeignObjectSvg(panel, { width: w, height: h });
    return await rasterizeSvgStringToPngBlob(svgStr, w, h);
  }

  function copyPngWithGesture(blobPromiseFactory, fallbackFilename, tabName) {
    const blobPromise = Promise.resolve().then(blobPromiseFactory);
    const canClipboardImg =
      typeof navigator !== "undefined" &&
      navigator.clipboard &&
      typeof navigator.clipboard.write === "function" &&
      typeof ClipboardItem !== "undefined";

    if (canClipboardImg) {
      try {
        // Synchronous call inside click gesture so Safari/Chrome preserve user activation
        const item = new ClipboardItem({ "image/png": blobPromise });
        navigator.clipboard
          .write([item])
          .then(() => showToast(t("export.copied_png_clipboard"), "ok"))
          .catch(async (err) => {
            if (err && /tainted|security/i.test(String(err.name || err.message || ""))) {
              openTaintedScreenshotFallback(tabName || state.tab);
              return;
            }
            try {
              const b = await blobPromise;
              downloadBlob(b, fallbackFilename);
              showToast(t("export.clipboard_unavailable_downloaded", { file: fallbackFilename }), "info");
            } catch (e2) {
              openTaintedScreenshotFallback(tabName || state.tab);
            }
          });
        return;
      } catch (err) {
        // Fall through to blob download / Layer B fallback
      }
    }

    blobPromise
      .then((blob) => {
        downloadBlob(blob, fallbackFilename);
        showToast(t("toast.downloaded_file", { file: fallbackFilename }), "info");
      })
      .catch(() => {
        openTaintedScreenshotFallback(tabName || state.tab);
      });
  }

  function downloadActiveGraphSvg() {
    const svgEl = getActiveGraphSvgElement();
    if (!svgEl) {
      showToast(t("export.no_svg_on_tab"), "warn");
      return;
    }
    const resolved = resolveSvgCssVars(svgEl, {});
    const svgStr = new XMLSerializer().serializeToString(resolved);
    const repoId = (SNAP.meta && SNAP.meta.repo_id) || "repo";
    const fname = `eos-${repoId}-${state.tab}.svg`;
    downloadTextFile(svgStr, fname, "image/svg+xml;charset=utf-8");
    showToast(t("toast.downloaded_file", { file: fname }), "ok");
  }

  function initExportMenu() {
    const btn = document.getElementById("exportMenuBtn");
    const menu = document.getElementById("exportDropdown");
    const wrap = document.getElementById("exportMenuWrap");
    if (!btn || !menu || !wrap) return;

    const closeMenu = () => {
      menu.hidden = true;
      btn.setAttribute("aria-expanded", "false");
    };

    const renderMenu = () => {
      const hasGraph = Boolean(getActiveGraphSvgElement());
      const isDag = (state.tab === "dag" || (state.tab === "graphs" && state.graphsMode !== "knowledge")) && hasGraph;
      menu.innerHTML = `
        <button type="button" class="export-menu-item" role="menuitem" data-exp-act="copy_png">
          <span>📷 ${esc(t("export.copy_png"))}</span>
        </button>
        ${
          isDag
            ? `<button type="button" class="export-menu-item" role="menuitem" data-exp-act="copy_full_dag_png">
                <span>🗺 ${esc(t("export.copy_full_dag_png"))}</span>
              </button>`
            : ""
        }
        ${
          hasGraph
            ? `<button type="button" class="export-menu-item" role="menuitem" data-exp-act="download_svg">
                <span>⬇ ${esc(t("export.download_svg"))}</span>
              </button>`
            : ""
        }
        <div class="export-menu-sep"></div>
        <button type="button" class="export-menu-item" role="menuitem" data-exp-act="tab_json">
          <span>{} ${esc(t("export.json"))}</span>
        </button>
        <button type="button" class="export-menu-item" role="menuitem" data-exp-act="tab_md">
          <span>📝 ${esc(t("export.markdown"))}</span>
        </button>
        <button type="button" class="export-menu-item" role="menuitem" data-exp-act="full_snapshot">
          <span>📦 ${esc(t("export.full_snapshot"))}</span>
        </button>
        <button type="button" class="export-menu-item" role="menuitem" data-exp-act="print_pdf">
          <span>🖨 ${esc(t("export.print_pdf"))}</span>
        </button>
      `;
    };

    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      const willOpen = menu.hidden;
      if (willOpen) {
        renderMenu();
        menu.hidden = false;
        btn.setAttribute("aria-expanded", "true");
      } else {
        closeMenu();
      }
    });

    menu.addEventListener("click", (e) => {
      const item = e.target.closest("[data-exp-act]");
      if (!item) return;
      const act = item.dataset.expAct;
      const repoId = (SNAP.meta && SNAP.meta.repo_id) || "repo";
      closeMenu();
      if (act === "copy_png") {
        copyPngWithGesture(() => captureActiveTabPngBlob({ fullGraph: false }), `eos-${repoId}-${state.tab}.png`, state.tab);
      } else if (act === "copy_full_dag_png") {
        copyPngWithGesture(() => captureActiveTabPngBlob({ fullGraph: true }), `eos-${repoId}-dag-full.png`, "dag");
      } else if (act === "download_svg") {
        downloadActiveGraphSvg();
      } else if (act === "tab_json") {
        exportTabJson(state.tab);
      } else if (act === "tab_md") {
        exportTabMarkdown(state.tab);
      } else if (act === "full_snapshot") {
        exportFullSnapshotJson();
      } else if (act === "print_pdf") {
        window.print();
      }
    });

    document.addEventListener("click", (e) => {
      if (!wrap.contains(e.target)) closeMenu();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && !menu.hidden) closeMenu();
    });
  }

  // --- Model & Provider Settings Modal ---
  async function openSettingsModal() {
    const rawOpts = arguments.length > 0 ? arguments[0] : undefined;
    const options = rawOpts && typeof rawOpts === "object" ? rawOpts : {};
    let settingsFetchFailed = false;
    if (RUNTIME.settings_api) {
      if (!options.preserveOpen || !state.chatSettings) {
        try {
          const res = await fetch(RUNTIME.settings_api, { cache: "no-store" });
          if (!res.ok) throw new Error(`HTTP ${res.status}`);
          state.chatSettings = await res.json();
        } catch (err) {
          settingsFetchFailed = true;
          if (!options.preserveOpen) {
            showToast(t("settings.server_unreachable"), "warn");
          }
        }
      }
    }

    state.activeInspectorUid = "__settings__";
    state.activeInspectorForm = null;

    const s = state.chatSettings;
    const providers = (s && Array.isArray(s.providers)) ? s.providers : [];
    const localesMeta = getLocalesMeta();
    const curLocale = getCurrentLocale();
    const formatLangOption = (m) => (m.nativeName === m.englishName ? m.nativeName : `${m.nativeName} (${m.englishName})`);

    const sourceBadgeText = s
      ? (s.source === "repo"
          ? t("settings.source_repo")
          : s.source === "global"
          ? t("settings.source_global")
          : s.source === "env"
          ? t("settings.source_env")
          : t("settings.source_local"))
      : t("settings.browser_prefs_badge");

    document.getElementById("inspectorBadges").innerHTML = `
      <span class="pill pill-mono">${esc(t("settings.badge"))}</span>
      <span class="pill">${esc(sourceBadgeText)}</span>
    `;
    document.getElementById("inspectorTitle").textContent = t("settings.title");

    const aiSectionHtml = RUNTIME.settings_api && s
      ? `<div class="settings-note">
          <strong>${esc(t("settings.agnostic_title"))}</strong> ${esc(t("settings.agnostic_body_pre"))}
          <code>eos/epic.py</code>.
          ${esc(t("settings.agnostic_body_post"))}
        </div>

        <form id="eosSettingsForm" class="inline-form">
          <label style="font-size:12px;font-weight:600">${esc(t("settings.provider_label"))}
            <select name="provider" id="settingsProviderSelect">
              ${providers.map((p) => `<option value="${esc(p.id)}" ${p.id === s.provider ? "selected" : ""}>${esc(p.label)}</option>`).join("")}
            </select>
          </label>
          <div id="settingsProviderHint" style="font-size:12px;color:var(--text-secondary)"></div>

          <label style="font-size:12px;font-weight:600">${esc(t("settings.model_label"))}
            <input type="text" name="model" id="settingsModelInput" value="${esc(s.model || "")}" placeholder="${esc(t("settings.model_placeholder"))}">
          </label>

          <div id="localDetectRow" style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
            <button type="button" id="detectModelsBtn" class="btn btn-sm">${esc(t("settings.detect_models"))}</button>
            <span id="detectModelsStatus" style="font-size:11.5px;color:var(--text-secondary)"></span>
          </div>
          <div id="detectedModelsPills" class="detected-models-row"></div>

          <label style="font-size:12px;font-weight:600">${esc(t("settings.base_url_label"))} <span style="font-weight:400;color:var(--text-muted)">${esc(t("settings.base_url_hint"))}</span>
            <input type="text" name="base_url" id="settingsBaseUrlInput" value="${esc(s.base_url || "")}" placeholder="http://127.0.0.1:11434/v1 or https://openrouter.ai/api/v1">
          </label>

          <label style="font-size:12px;font-weight:600">${esc(t("settings.api_key_env_label"))} <span style="font-weight:400;color:var(--text-muted)">${esc(t("settings.api_key_env_hint"))}</span>
            <input type="text" name="api_key_env" id="settingsKeyEnvInput" value="${esc(s.api_key_env || "")}" placeholder="e.g. OPENROUTER_API_KEY, OPENAI_API_KEY, ANTHROPIC_API_KEY, GEMINI_API_KEY">
          </label>
          <div id="settingsKeyBadge" style="font-size:12px">
            ${
              !s.requires_key
                ? `<span class="pill pill-ready">${esc(t("settings.no_key_required"))}</span>`
                : s.api_key_present
                ? `<span class="pill pill-ready">✓ ${esc(t("settings.key_detected", { env: s.api_key_env }))}</span>`
                : `<span class="pill pill-held">${esc(t("settings.key_missing", { env: s.api_key_env || "API_KEY" }))}</span>`
            }
          </div>

          <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px">
            <label style="font-size:12px;font-weight:600">${esc(t("settings.context_budget_label"))}
              <input type="number" name="context_budget_tokens" min="4000" max="128000" step="1000" value="${esc(s.context_budget_tokens || 16000)}">
            </label>
            <label style="font-size:12px;font-weight:600">${esc(t("settings.rollover_pct_label"))}
              <input type="number" name="auto_rollover_pct" min="50" max="95" step="5" value="${esc(Math.round((s.auto_rollover_ratio || 0.8) * 100))}">
            </label>
          </div>

          <label style="font-size:12px;font-weight:600">${esc(t("settings.save_scope_label"))}
            <select name="scope">
              <option value="global" ${s.source !== "repo" ? "selected" : ""}>${esc(t("settings.scope_global"))}</option>
              <option value="repo" ${s.source === "repo" ? "selected" : ""}>${esc(t("settings.scope_repo"))}</option>
              ${s.has_repo_override ? `<option value="clear_repo">${esc(t("settings.scope_clear_repo"))}</option>` : ""}
            </select>
          </label>

          <div style="display:flex;gap:8px;justify-content:flex-end;margin-top:4px">
            <button type="submit" class="btn btn-primary btn-sm">${esc(t("settings.save"))}</button>
          </div>
        </form>

        <div style="font-size:11.5px;color:var(--text-muted);margin-top:8px">
          ${esc(t("settings.storage_note_pre"))} <code>.eos-chat/sessions/</code>.
          ${esc(t("settings.storage_note_post"))}
        </div>`
      : `<div class="settings-note">${esc(settingsFetchFailed ? t("settings.server_unreachable") : t("settings.ai_readonly_note"))}</div>`;

    document.getElementById("inspectorBody").innerHTML = `
      <div class="panel" style="margin-bottom:14px;border-color:color-mix(in srgb, var(--accent) 45%, var(--border))">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap">
          <div>
            <strong style="font-size:13.5px">🌐 ${esc(t("settings.language_section"))}</strong>
            <div style="font-size:12px;color:var(--text-secondary);margin-top:2px">${esc(t("settings.language_hint"))}</div>
          </div>
          <label style="display:flex;flex-direction:column;gap:4px;min-width:220px;font-size:12px;font-weight:600">
            <span>${esc(t("settings.language_label"))}</span>
            <select id="settingsLanguageSelect" aria-label="${esc(t("settings.language_label"))}">
              ${localesMeta.map((m) => `<option value="${esc(m.code)}" ${m.code === curLocale ? "selected" : ""}>${esc(formatLangOption(m))}</option>`).join("")}
            </select>
          </label>
        </div>
      </div>
      ${
        hasBoardTab()
          ? `<div class="panel" style="margin-bottom:14px;display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;border-color:color-mix(in srgb, var(--accent) 45%, var(--border))">
              <div>
                <strong style="font-size:13.5px">👥 ${esc(t("settings.team_title"))}</strong>
                <div style="font-size:12px;color:var(--text-secondary);margin-top:2px">${esc(t("settings.team_desc"))}</div>
              </div>
              <button type="button" id="settingsOpenGovBtn" class="btn btn-primary btn-sm">${esc(t("settings.team_open"))}</button>
            </div>`
          : ""
      }
      ${
        isDesktopAlertsSupported()
          ? `<div class="panel" style="margin-bottom:14px;display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap">
              <div>
                <strong style="font-size:13.5px">🔔 ${esc(t("settings.alerts_title"))}</strong>
                <div style="font-size:12px;color:var(--text-secondary);margin-top:2px">${esc(t("settings.alerts_desc"))}</div>
              </div>
              <button type="button" id="settingsAlertsToggleBtn" class="btn btn-sm ${isDesktopAlertsActive() ? "btn-alerts-on" : ""}">${esc(isDesktopAlertsActive() ? t("settings.alerts_on") : t("settings.alerts_enable"))}</button>
            </div>`
          : ""
      }
      <div class="panel" style="margin-bottom:14px;display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap">
        <div>
          <strong style="font-size:13.5px">💬 ${esc(t("settings.fab_title"))}</strong>
          <div style="font-size:12px;color:var(--text-secondary);margin-top:2px">${esc(t("settings.fab_desc"))}</div>
        </div>
        <label class="checkbox-label">
          <input type="checkbox" id="settingsShowChatFabChk" ${!isChatFabHidden() ? "checked" : ""}>
          <span>${esc(t("settings.fab_show"))}</span>
        </label>
      </div>
      <div class="panel" style="margin-bottom:14px;display:flex;flex-direction:column;gap:10px">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap">
          <div>
            <strong style="font-size:13.5px">🔄 ${esc(t("settings.updates_title"))}</strong>
            <div style="font-size:12px;color:var(--text-secondary);margin-top:2px">${esc(t("settings.updates_desc"))}</div>
          </div>
          <button type="button" id="settingsCheckUpdatesBtn" class="btn btn-sm" ${RUNTIME.check_updates_api ? "" : "disabled"}>${esc(t("settings.updates_check_btn"))}</button>
        </div>
        <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap">
          <label class="checkbox-label">
            <input type="checkbox" id="settingsUpdatesOptInChk" ${isUpstreamUpdateOptIn() ? "checked" : ""}>
            <span>${esc(t("settings.updates_opt_in_label"))}</span>
          </label>
          <span id="settingsUpdatesStatus" style="font-size:12px;color:var(--text-secondary)">${
            !RUNTIME.check_updates_api
              ? esc(t("settings.updates_writable_hint"))
              : state.upstreamUpdateResult
              ? (state.upstreamUpdateResult.ok
                  ? (state.upstreamUpdateResult.update_available
                      ? esc(t("settings.updates_available_status", { version: state.upstreamUpdateResult.latest_version }))
                      : esc(t("settings.updates_up_to_date", { version: state.upstreamUpdateResult.current_version || INITIAL_EOS_VERSION || "?" })))
                  : esc(t("settings.updates_offline")))
              : ""
          }</span>
        </div>
      </div>
      ${aiSectionHtml}
    `;

    const langSel = document.getElementById("settingsLanguageSelect");
    if (langSel) {
      langSel.addEventListener("change", async () => {
        const chosen = langSel.value;
        const applied = await setLocale(chosen, { persist: true });
        const meta = getLocaleMeta(applied);
        showToast(t("settings.language_switched", { language: formatLangOption(meta) }), "ok");
      });
    }

    const settingsOpenGovBtn = document.getElementById("settingsOpenGovBtn");
    if (settingsOpenGovBtn) {
      settingsOpenGovBtn.addEventListener("click", () => openGovernanceModal());
    }
    const settingsAlertsBtn = document.getElementById("settingsAlertsToggleBtn");
    if (settingsAlertsBtn) {
      settingsAlertsBtn.addEventListener("click", async () => {
        await toggleDesktopAlerts();
        const active = isDesktopAlertsActive();
        settingsAlertsBtn.classList.toggle("btn-alerts-on", active);
        settingsAlertsBtn.textContent = active ? t("settings.alerts_on") : t("settings.alerts_enable");
      });
    }
    const settingsFabChk = document.getElementById("settingsShowChatFabChk");
    if (settingsFabChk) {
      settingsFabChk.addEventListener("change", () => {
        setChatFabHidden(!settingsFabChk.checked);
      });
    }
    const settingsUpdatesOptInChk = document.getElementById("settingsUpdatesOptInChk");
    const settingsCheckUpdatesBtn = document.getElementById("settingsCheckUpdatesBtn");
    const settingsUpdatesStatus = document.getElementById("settingsUpdatesStatus");
    const runSettingsUpdateCheck = async (forceCheck) => {
      if (!RUNTIME.check_updates_api) {
        if (settingsUpdatesStatus) settingsUpdatesStatus.textContent = t("settings.updates_writable_hint");
        return;
      }
      if (settingsUpdatesStatus) settingsUpdatesStatus.textContent = t("settings.updates_checking");
      if (settingsCheckUpdatesBtn) settingsCheckUpdatesBtn.disabled = true;
      const res = await checkUpstreamUpdates({ force: Boolean(forceCheck) });
      if (settingsCheckUpdatesBtn) settingsCheckUpdatesBtn.disabled = false;
      if (!settingsUpdatesStatus) return;
      if (res && res.ok) {
        settingsUpdatesStatus.textContent = res.update_available
          ? t("settings.updates_available_status", { version: res.latest_version })
          : t("settings.updates_up_to_date", { version: res.current_version || INITIAL_EOS_VERSION || "?" });
      } else {
        settingsUpdatesStatus.textContent = t("settings.updates_offline");
      }
    };
    if (settingsUpdatesOptInChk) {
      settingsUpdatesOptInChk.addEventListener("change", () => {
        const enabled = setUpstreamUpdateOptIn(settingsUpdatesOptInChk.checked);
        if (enabled && RUNTIME.check_updates_api) {
          void runSettingsUpdateCheck(false);
        }
      });
    }
    if (settingsCheckUpdatesBtn) {
      settingsCheckUpdatesBtn.addEventListener("click", () => {
        void runSettingsUpdateCheck(true);
      });
    }

    const settingsForm = document.getElementById("eosSettingsForm");
    if (settingsForm && s) {
      const provSel = document.getElementById("settingsProviderSelect");
      const hintEl = document.getElementById("settingsProviderHint");
      const modelInput = document.getElementById("settingsModelInput");
      const baseInput = document.getElementById("settingsBaseUrlInput");
      const keyInput = document.getElementById("settingsKeyEnvInput");
      const detectRow = document.getElementById("localDetectRow");

      function syncProviderMeta(applyDefaults) {
        const spec = providers.find((p) => p.id === provSel.value) || providers[0];
        if (!spec) return;
        hintEl.textContent = spec.notes || "";
        detectRow.style.display = spec.local_detect ? "flex" : "none";
        if (applyDefaults) {
          modelInput.value = spec.default_model || "";
          baseInput.value = spec.default_base_url || "";
          keyInput.value = spec.default_api_key_env || "";
        }
      }
      syncProviderMeta(false);
      provSel.addEventListener("change", () => syncProviderMeta(true));

      const detectBtn = document.getElementById("detectModelsBtn");
      if (detectBtn) {
        detectBtn.addEventListener("click", async () => {
          const st = document.getElementById("detectModelsStatus");
          const pills = document.getElementById("detectedModelsPills");
          st.textContent = t("settings.detecting_models");
          pills.innerHTML = "";
          try {
            const res = await fetch(`${RUNTIME.detect_models_api}?base_url=${encodeURIComponent(baseInput.value.trim())}`, { cache: "no-store" });
            const data = await res.json();
            if (!data.ok || !data.models || !data.models.length) {
              st.textContent = data.error || t("settings.no_local_models");
              return;
            }
            st.textContent = t("settings.found_local_models", { count: data.models.length });
            pills.innerHTML = data.models
              .map((m) => `<button type="button" class="btn btn-sm" data-pick-model="${esc(m)}">${esc(m)}</button>`)
              .join("");
            pills.querySelectorAll("[data-pick-model]").forEach((btn) => {
              btn.addEventListener("click", () => {
                modelInput.value = btn.dataset.pickModel;
              });
            });
          } catch (e) {
            st.textContent = t("settings.local_models_error");
          }
        });
      }

      settingsForm.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        const fd = new FormData(ev.target);
        const body = {
          provider: String(fd.get("provider") || "local"),
          model: String(fd.get("model") || ""),
          base_url: String(fd.get("base_url") || ""),
          api_key_env: String(fd.get("api_key_env") || ""),
          context_budget_tokens: parseInt(String(fd.get("context_budget_tokens") || "16000"), 10) || 16000,
          auto_rollover_ratio: (parseInt(String(fd.get("auto_rollover_pct") || "80"), 10) || 80) / 100,
          scope: String(fd.get("scope") || "global"),
        };
        try {
          const res = await fetch(RUNTIME.settings_api, {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
              "X-EOS-CSRF": RUNTIME.csrf_token || "",
            },
            body: JSON.stringify(body),
          });
          const data = await res.json();
          if (!res.ok) {
            showToast(data.message || data.error || t("settings.save_failed"), "error");
            return;
          }
          state.chatSettings = data.settings;
          broadcastSyncEvent("data-mutated", { url: RUNTIME.settings_api });
          showToast(t("settings.saved_toast", { provider: data.settings.provider_label, model: data.settings.model }), "success");
          inspectorDialog.close();
          if (state.chatOpen) {
            await loadChatState(null);
          }
        } catch (e) {
          showToast(t("settings.endpoint_unreachable"), "error");
        }
      });
    }

    if (!inspectorDialog.open) {
      inspectorDialog.showModal();
    }
    if (!options.preserveOpen) {
      inspectorBody.scrollTop = 0;
    }
  }

  // --- Agentic Chat Drawer (Rolling Phased Archive + Searchable History) ---
  async function loadChatState(phaseId) {
    if (!RUNTIME.chat_state_api) return;
    try {
      const url = phaseId ? `${RUNTIME.chat_state_api}?phase=${encodeURIComponent(phaseId)}` : RUNTIME.chat_state_api;
      const res = await fetch(url, { cache: "no-store" });
      if (!res.ok) return;
      const data = await res.json();
      state.chatLoaded = true;
      state.chatActivePhase = data.active_phase || "phase-001";
      state.chatSelectedPhase = data.selected_phase || state.chatActivePhase;
      state.chatViewingArchive = Boolean(data.is_viewing_archive);
      state.chatSelectedSummary = data.selected_summary || "";
      state.chatPhases = Array.isArray(data.phases) ? data.phases : [];
      state.chatTokenMeter = data.token_meter || null;
      state.chatMessages = Array.isArray(data.messages) ? data.messages : [];
      if (data.settings) {
        state.chatSettings = { ...(state.chatSettings || {}), ...data.settings };
      }
      renderChat();
    } catch (e) {}
  }

  async function startNewChatPhase() {
    if (!RUNTIME.chat_new_phase_api) return;
    try {
      const res = await fetch(RUNTIME.chat_new_phase_api, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-EOS-CSRF": RUNTIME.csrf_token || "",
        },
        body: JSON.stringify({ reason: "Manual fresh phase from EOS Dashboard" }),
      });
      const data = await res.json();
      if (!res.ok) {
        showToast(data.message || t("chat.new_phase_failed"), "error");
        return;
      }
      if (data.created_new) {
        showToast(t("chat.new_phase_created", { prev: data.previous_phase, next: data.active_phase }), "success");
      } else {
        showToast(t("chat.phase_already_fresh", { phase: data.active_phase }), "info");
      }
      state.chatHistoryOpen = false;
      await loadChatState(null);
    } catch (e) {
      showToast(t("chat.phase_endpoint_unreachable"), "error");
    }
  }

  async function runChatHistorySearch(q) {
    state.chatSearchQuery = q;
    if (!RUNTIME.chat_search_api || !q.trim()) {
      state.chatSearchHits = [];
      renderChatHistoryPanel();
      return;
    }
    try {
      const res = await fetch(`${RUNTIME.chat_search_api}?q=${encodeURIComponent(q.trim())}`, { cache: "no-store" });
      if (!res.ok) return;
      const data = await res.json();
      state.chatSearchHits = Array.isArray(data.hits) ? data.hits : [];
      renderChatHistoryPanel();
    } catch (e) {}
  }

  function renderChatHistoryPanel() {
    const panel = document.getElementById("chatHistoryPanel");
    if (!panel) return;
    panel.hidden = !state.chatHistoryOpen;
    if (!state.chatHistoryOpen) return;

    const phases = (state.chatPhases || []).slice().reverse();
    const hits = state.chatSearchHits || [];
    const q = (state.chatSearchQuery || "").trim();

    panel.innerHTML = `
      <input type="search" id="chatHistorySearch" value="${esc(state.chatSearchQuery)}" placeholder="${esc(t("chat.history_search_placeholder"))}">
      ${
        q
          ? `<div style="font-size:11px;font-weight:600;color:var(--text-muted)">${esc(t("chat.search_results_count", { count: hits.length }))}</div>
             ${
               hits.length
                 ? hits
                     .slice(0, 8)
                     .map(
                       (h) => `<button type="button" class="chat-phase-item" data-open-phase="${esc(h.phase_id)}">
                         <div><span class="pill pill-mono">${esc(h.phase_id)}</span> <span class="pill">${esc(h.role)}</span></div>
                         <div style="margin-top:3px;color:var(--text-secondary)">${esc(h.excerpt)}</div>
                       </button>`
                     )
                     .join("")
                 : `<div style="font-size:11.5px;color:var(--text-muted)">${esc(t("chat.no_matching_archived"))}</div>`
             }`
          : `<div style="font-size:11px;font-weight:600;color:var(--text-muted)">${esc(t("chat.saved_history_heading", { count: phases.length }))}</div>
             ${
               phases
                 .map(
                   (p) => `<button type="button" class="chat-phase-item ${p.id === state.chatSelectedPhase ? "is-active" : ""}" data-open-phase="${esc(p.id)}">
                     <div style="display:flex;justify-content:space-between;gap:6px">
                       <strong>${esc(p.id)} · ${esc(p.title || p.id)}</strong>
                       <span class="pill">${esc(p.sealed_at ? t("chat.archived_badge") : t("status.active"))} · ${p.turn_count || 0}t</span>
                     </div>
                     ${p.summary_preview ? `<div style="margin-top:3px;font-size:11px;color:var(--text-secondary)">${esc(p.summary_preview)}</div>` : ""}
                   </button>`
                 )
                 .join("")
             }`
      }
    `;

    const sInput = document.getElementById("chatHistorySearch");
    if (sInput) {
      sInput.addEventListener("input", (e) => {
        runChatHistorySearch(e.target.value);
      });
    }
  }

  function isChatFabHidden() {
    try {
      return localStorage.getItem("eos_chat_fab_hidden") === "1";
    } catch (e) {
      return Boolean(state.chatFabHidden);
    }
  }

  function syncChatFabVisibility() {
    const hidden = Boolean(state.chatFabHidden);
    const wrap = document.getElementById("chatFabWrap");
    const fab = document.getElementById("chatFabBtn");
    if (wrap) wrap.hidden = hidden;
    if (fab) {
      fab.hidden = hidden;
      fab.setAttribute("aria-expanded", String(Boolean(state.chatOpen)));
    }
    const toggleBtn = document.getElementById("chatToggleBtn");
    if (toggleBtn) {
      toggleBtn.setAttribute("aria-expanded", String(Boolean(state.chatOpen)));
    }
  }

  function setChatFabHidden(hidden) {
    const next = Boolean(hidden);
    state.chatFabHidden = next;
    try {
      if (next) localStorage.setItem("eos_chat_fab_hidden", "1");
      else localStorage.removeItem("eos_chat_fab_hidden");
    } catch (e) {}
    syncChatFabVisibility();
  }

  async function toggleChatDrawer(forceOpen) {
    state.chatOpen = typeof forceOpen === "boolean" ? forceOpen : !state.chatOpen;
    renderChat();
    if (state.chatOpen) {
      if (!state.chatLoaded && RUNTIME.chat_state_api) {
        await loadChatState(null);
      }
      const chatInput = document.getElementById("chatInput");
      if (chatInput && typeof chatInput.focus === "function") chatInput.focus();
    }
  }

  function renderChat() {
    const drawer = document.getElementById("chatDrawer");
    if (drawer) drawer.hidden = !state.chatOpen;
    syncChatFabVisibility();
    if (!state.chatOpen) return;

    const liveChat = Boolean(RUNTIME.chat_state_api);
    const histBtn = document.getElementById("chatHistoryBtn");
    const newPhaseBtn = document.getElementById("chatNewPhaseBtn");
    const setBtn = document.getElementById("chatSettingsBtn");
    if (histBtn) {
      histBtn.hidden = !liveChat;
      histBtn.setAttribute("aria-pressed", String(Boolean(state.chatHistoryOpen)));
    }
    if (newPhaseBtn) newPhaseBtn.hidden = !liveChat;
    if (setBtn) setBtn.hidden = !RUNTIME.settings_api;

    const s = state.chatSettings;
    const providerTxt = s ? `${s.provider === "local" ? t("chat.local_free") : `${s.provider}:${s.model}`}` : t("chat.local_free");
    const sub = document.getElementById("chatSubtitle");
    sub.textContent = RUNTIME.writable
      ? t("chat.subtitle_writable", { provider: providerTxt })
      : RUNTIME.chat_api
      ? t("chat.subtitle_ro", { provider: providerTxt })
      : t("chat.subtitle_offline");

    const phaseBar = document.getElementById("chatPhaseBar");
    if (phaseBar) {
      const tm = state.chatTokenMeter;
      const totalSaved = (state.chatPhases || []).length;
      const showPhaseBar = Boolean(
        liveChat &&
        tm &&
        (state.chatViewingArchive || totalSaved > 1 || (tm.percent || 0) >= 70)
      );
      if (showPhaseBar) {
        const effK = (tm.effective_tokens / 1000).toFixed(1);
        const budK = Math.round(tm.budget_tokens / 1000);
        const warnCls = tm.percent >= 70 ? "is-warn" : "";
        phaseBar.hidden = false;
        phaseBar.innerHTML = `
          <span style="display:inline-flex;align-items:center;gap:6px">
            <span class="pill pill-mono" title="${esc(t("chat.segment_title"))}">${esc(state.chatSelectedPhase)}</span>
            ${
              state.chatViewingArchive
                ? `<button type="button" class="btn btn-sm" data-open-phase="${esc(state.chatActivePhase)}" title="${esc(t("chat.back_current_title"))}">${esc(t("chat.back_current_btn"))}</button>`
                : `<span>${esc(t("chat.saved_chats_count", { count: totalSaved }))}</span>`
            }
          </span>
          <span class="token-meter" title="${esc(t("chat.token_meter_title", { tokens: formatLocalizedNumber(tm.rollover_at_tokens) }))}">
            <span>~${effK}k / ${budK}k tok</span>
            <span class="token-bar"><span class="token-bar-fill ${warnCls}" style="width:${tm.percent}%"></span></span>
          </span>
        `;
      } else {
        phaseBar.hidden = true;
      }
    }

    renderChatHistoryPanel();

    const inputEl = document.getElementById("chatInput");
    if (inputEl) {
      inputEl.disabled = state.chatViewingArchive;
      inputEl.placeholder = state.chatViewingArchive
        ? t("chat.archived_placeholder", { selected: state.chatSelectedPhase, active: state.chatActivePhase })
        : t("chat.input_placeholder");
    }

    const box = document.getElementById("chatMessages");
    const msgsToRender = state.chatMessages.slice();
    if (!msgsToRender.length && !state.chatViewingArchive) {
      const c = (SNAP.meta && SNAP.meta.counts) || {};
      msgsToRender.push({
        role: "assistant",
        text: t("chat.welcome_message", {
          repo: (SNAP.meta && SNAP.meta.repo_name) || "this repo",
          epics: c.epics || 0,
          claimed: c.claimed || 0,
          ready: c.ready_now || 0,
        }),
        proposals: [],
      });
    }

    const summaryCard =
      state.chatViewingArchive && state.chatSelectedSummary
        ? `<div class="chat-bubble system"><div class="md-body">${renderMarkdown(state.chatSelectedSummary)}</div></div>`
        : "";

    box.innerHTML =
      summaryCard +
      msgsToRender
        .map((m, idx) => {
          if (m.role === "system") {
            return `<div class="chat-bubble system">${inlineMd(m.text || "")}</div>`;
          }
          if (m.role === "user") {
            return `<div class="chat-bubble user">${esc(m.text)}</div>`;
          }
          const propsHtml = (m.proposals || [])
            .map((p, pidx) => {
              const key = `${idx}-${pidx}`;
              state.pendingProposals.set(key, p);
              const applied = p._applied;
              const dismissed = p._dismissed;
              return `<div class="proposal-card">
                <div class="proposal-card-title">${esc(p.label || p.action)}</div>
                <div style="font-size:12px;color:var(--text-secondary)">${inlineMd(p.summary || "")}</div>
                ${p.cli_preview && !RUNTIME.writable ? `<pre style="margin:6px 0 0;padding:6px 8px;font-size:11px"><code>${esc(p.cli_preview)}</code></pre>` : ""}
                <div class="proposal-actions">
                  ${
                    applied
                      ? `<span class="pill pill-ready">${esc(t("chat.applied"))}</span>`
                      : dismissed
                      ? `<span class="pill">${esc(t("chat.dismissed"))}</span>`
                      : RUNTIME.writable
                      ? `<button type="button" class="btn btn-primary btn-sm" data-approve-proposal="${key}">${esc(t("chat.approve_apply"))}</button>
                         <button type="button" class="btn btn-sm" data-dismiss-proposal="${key}">${esc(t("chat.dismiss"))}</button>`
                      : `<span class="pill">${esc(t("chat.ro_apply_hint"))}</span>`
                  }
                </div>
              </div>`;
            })
            .join("");
          const fallbackNote = m.fallback_reason
            ? `<div style="margin-top:6px;font-size:11px;color:var(--warn)">${esc(t("chat.fallback_prefix"))} ${esc(m.fallback_reason)}</div>`
            : "";
          return `<div class="chat-bubble assistant">
            <div class="md-body">${renderMarkdown(m.text)}</div>
            ${fallbackNote}
            ${propsHtml}
          </div>`;
        })
        .join("");
    box.scrollTop = box.scrollHeight;
  }

  function offlineChatAnswer(q) {
    const low = q.toLowerCase();
    const cards = (SNAP.items || []).filter((i) => i.item_kind === "card");
    if (low.includes("claimed") || low.includes("locked") || low.includes("working")) {
      const cl = cards.filter((c) => c.claimed);
      return cl.length
        ? `**${t("chat.offline_claimed_hdr", { count: cl.length })}**\n` + cl.slice(0, 8).map((c) => `- \`${c.uid}\` — ${c.title} *(${t("export.md_claimed_by", { actor: c.claimed_by })})*`).join("\n")
        : t("chat.offline_no_claimed");
    }
    if (low.includes("ready")) {
      const rd = cards.filter((c) => c.effective_status === "ready");
      return rd.length
        ? `**${t("chat.offline_ready_hdr", { count: rd.length })}**\n` + rd.slice(0, 8).map((c) => `- \`${c.uid}\` — ${c.title}`).join("\n")
        : t("chat.offline_no_ready");
    }
    const hits = (SNAP.items || []).filter((it) => matchesQuery(`${it.uid} ${it.title} ${it.excerpt} ${(it.tags || []).join(" ")}`, q));
    if (hits.length) {
      return `${t("chat.offline_found_hdr", { count: hits.length })}\n` + hits.slice(0, 8).map((it) => `- \`${it.uid}\` [${it.stream_title}] — ${it.title}`).join("\n");
    }
    return t("chat.offline_default");
  }

  async function sendChatMessage(text) {
    const clean = text.trim();
    if (!clean || state.chatViewingArchive) return;
    state.chatMessages.push({ role: "user", text: clean });
    renderChat();

    if (!RUNTIME.chat_api) {
      state.chatMessages.push({ role: "assistant", text: offlineChatAnswer(clean), proposals: [] });
      renderChat();
      return;
    }

    try {
      const res = await fetch(RUNTIME.chat_api, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-EOS-CSRF": RUNTIME.csrf_token || "",
        },
        body: JSON.stringify({
          message: clean,
          history: state.chatMessages.slice(-8).map((m) => ({ role: m.role, text: m.text })),
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        state.chatMessages.push({ role: "assistant", text: `${t("chat.error_prefix")} ${data.message || data.error || res.status}`, proposals: [] });
      } else {
        state.chatMessages.push({
          role: "assistant",
          text: data.reply || t("status.done"),
          proposals: Array.isArray(data.proposals) ? data.proposals : [],
          fallback_reason: data.fallback_reason || "",
        });
        if (data.token_meter) state.chatTokenMeter = data.token_meter;
        if (Array.isArray(data.phases)) state.chatPhases = data.phases;
        if (data.rolled_over && data.active_phase) {
          showToast(t("chat.rolled_over_toast", { prev: data.previous_phase, next: data.active_phase }), "info");
          await loadChatState(null);
          return;
        }
      }
    } catch (err) {
      state.chatMessages.push({ role: "assistant", text: t("chat.endpoint_unreachable"), proposals: [] });
    }
    renderChat();
  }

  // --- Global Event Delegation ---
  if (_HAS_DOCUMENT) {
  document.addEventListener("click", async (e) => {
    const approveBtn = e.target.closest("[data-approve-proposal]");
    if (approveBtn) {
      const prop = state.pendingProposals.get(approveBtn.dataset.approveProposal);
      if (prop) {
        const res = await executeControlAction(prop.action, prop.payload);
        if (res) {
          prop._applied = true;
          renderChat();
        }
      }
      return;
    }
    const dismissBtn = e.target.closest("[data-dismiss-proposal]");
    if (dismissBtn) {
      const prop = state.pendingProposals.get(dismissBtn.dataset.dismissProposal);
      if (prop) {
        prop._dismissed = true;
        renderChat();
      }
      return;
    }
    const resumeBtnGlobal = e.target.closest("[data-open-board-resume]");
    if (resumeBtnGlobal && state.tab !== "board") {
      openBoardResumeModal();
      return;
    }
    const ackBtn = e.target.closest("[data-ack-inbox]");
    if (ackBtn) {
      e.stopPropagation();
      const [epicId, entryId] = ackBtn.dataset.ackInbox.split("|");
      await executeControlAction("ack_inbox", { epic_id: epicId, entry_id: entryId, by: getLocalHandle() });
      return;
    }
    const openInboxRow = e.target.closest("[data-open-owner-inbox]");
    if (openInboxRow && !e.target.closest("button, a, input, textarea")) {
      const [epicId, entryId] = openInboxRow.dataset.openOwnerInbox.split("|");
      const entry = (SNAP.owner_inbox || []).find((x) => x.epic_id === epicId && x.id === entryId);
      if (entry) {
        openOwnerInboxDrawer(entry);
        return;
      }
    }
    const openBoardMsgEl = e.target.closest("[data-open-board-msg]");
    if (openBoardMsgEl && !e.target.closest("button, a, input, textarea")) {
      const mid = openBoardMsgEl.dataset.openBoardMsg;
      const b = SNAP.board || {};
      const effAtt = getEffectiveHumanAttentionState();
      const attMatch = effAtt.items.find((x) => x.id === mid);
      const msg = attMatch || (b.messages || []).find((x) => x.id === mid);
      if (msg) {
        if (attMatch && attMatch._effectiveUnread) {
          markHumanAttentionRead(mid, { silent: true, skipRender: false });
        }
        openBoardMessageDrawer(msg);
        return;
      }
    }
    const reclaimBtn = e.target.closest("[data-reclaim-card]");
    if (reclaimBtn) {
      e.stopPropagation();
      const it = itemByUid(reclaimBtn.dataset.reclaimCard);
      if (it) {
        const ok = await reclaimCardRequest(it.epic_id, it.id, false);
        if (ok && inspectorDialog && inspectorDialog.open && state.activeInspectorUid === it.uid) {
          openItemInspector(it.uid);
        }
      }
      return;
    }
    const quickCardActBtn = e.target.closest("[data-card-quick-action]");
    if (quickCardActBtn) {
      e.stopPropagation();
      const uid = quickCardActBtn.dataset.cardUid;
      const act = quickCardActBtn.dataset.cardQuickAction;
      if (uid && act) {
        state.activeInspectorForm = act;
        openItemInspector(uid);
      }
      return;
    }
    const inspFormBtn = e.target.closest("[data-insp-form]");
    if (inspFormBtn && state.activeInspectorUid) {
      state.activeInspectorForm = inspFormBtn.dataset.inspForm;
      openItemInspector(state.activeInspectorUid);
      return;
    }
    if (e.target.closest("[data-cancel-form]") && state.activeInspectorUid) {
      state.activeInspectorForm = null;
      openItemInspector(state.activeInspectorUid);
      return;
    }
    const quickPrioBtn = e.target.closest("[data-quick-prio]");
    if (quickPrioBtn) {
      const it = itemByUid(quickPrioBtn.dataset.quickPrio);
      if (it) {
        const ok = await executeControlAction("set_priority", { epic_id: it.epic_id, card_id: it.id, priority: 1, note: "Moved to top priority via EOS Dashboard" });
        if (ok) openItemInspector(it.uid);
      }
      return;
    }
    const clearHoldBtn = e.target.closest("[data-clear-hold]");
    if (clearHoldBtn) {
      const it = itemByUid(clearHoldBtn.dataset.clearHold);
      if (it) {
        const ok = await executeControlAction("set_hold", { epic_id: it.epic_id, card_id: it.id, hold: false });
        if (ok) openItemInspector(it.uid);
      }
      return;
    }
    const wakeCardBtn = e.target.closest("[data-wake-card]");
    if (wakeCardBtn) {
      e.stopPropagation();
      const it = itemByUid(wakeCardBtn.dataset.wakeCard);
      if (it) {
        const res = await wakeCardRequest(it.epic_id, it.id);
        if (res && inspectorDialog && inspectorDialog.open && state.activeInspectorUid === it.uid) {
          openItemInspector(it.uid);
        }
      }
      return;
    }
    const snoozeCardBtn = e.target.closest("[data-snooze-card]");
    if (snoozeCardBtn) {
      e.stopPropagation();
      const it = itemByUid(snoozeCardBtn.dataset.snoozeCard);
      if (it) {
        const res = await snoozeCardRequest(it.epic_id, it.id, { days: 7, clear: false });
        if (res && inspectorDialog && inspectorDialog.open && state.activeInspectorUid === it.uid) {
          openItemInspector(it.uid);
        }
      }
      return;
    }
    const clearWakeBtn = e.target.closest("[data-clear-wake]");
    if (clearWakeBtn) {
      e.stopPropagation();
      const it = itemByUid(clearWakeBtn.dataset.clearWake);
      if (it) {
        const res = await snoozeCardRequest(it.epic_id, it.id, { clear: true });
        if (res && inspectorDialog && inspectorDialog.open && state.activeInspectorUid === it.uid) {
          openItemInspector(it.uid);
        }
      }
      return;
    }
    const openItemBtn = e.target.closest("[data-open-item]");
    if (openItemBtn) {
      state.activeInspectorForm = null;
      openItemInspector(openItemBtn.dataset.openItem);
      return;
    }
    const openDecBtn = e.target.closest("[data-open-decision]");
    if (openDecBtn) {
      openDecisionInspector(openDecBtn.dataset.openDecision);
      return;
    }
    const gotoStream = e.target.closest("[data-goto-stream]");
    if (gotoStream) {
      state.kanbanMode = "stream";
      state.kanbanStream = gotoStream.dataset.gotoStream;
      setTab("kanban");
      return;
    }
    const kpiJump = e.target.closest("[data-kpi-jump]");
    if (kpiJump) {
      const target = kpiJump.dataset.kpiJump;
      if (target === "kanban-ready") {
        state.kanbanMode = "status";
        state.kanbanStream = "all";
        state.kanbanEpic = "all";
        state.kanbanQuickFilter = "ready";
        state.kanbanHideDone = true;
        setTab("kanban");
      } else if (target === "kanban-bugs") {
        state.kanbanMode = "status";
        state.kanbanStream = "all";
        state.kanbanEpic = "all";
        state.kanbanQuickFilter = "bugs";
        state.kanbanHideDone = true;
        setTab("kanban");
      } else if (target === "kanban-status") {
        state.kanbanMode = "status";
        state.kanbanStream = "all";
        state.kanbanEpic = "all";
        state.kanbanQuickFilter = "all";
        state.kanbanHideDone = false;
        setTab("kanban");
      } else {
        setTab(target);
      }
      return;
    }
    const reportBugFor = e.target.closest("[data-report-bug-for]");
    if (reportBugFor) {
      const src = itemByUid(reportBugFor.dataset.reportBugFor);
      openQuickAddModal({
        defaultKind: "bug",
        epicId: src ? src.epic_id : undefined,
        relatedUid: src ? src.uid : "",
      });
      return;
    }
    const jumpEpic = e.target.closest("[data-jump-epic]");
    if (jumpEpic) {
      if (inspectorDialog.open) inspectorDialog.close();
      state.epicsAutoFollow = false;
      state.selectedEpicId = jumpEpic.dataset.jumpEpic;
      state.selectedSpecKey = "master";
      setTab("epics");
      return;
    }
    const jumpDag = e.target.closest("[data-jump-dag]");
    if (jumpDag) {
      if (inspectorDialog.open) inspectorDialog.close();
      state.dagAutoFollow = false;
      state.dagEpic = jumpDag.dataset.jumpDag;
      state.dagPanX = 16;
      state.dagPanY = 16;
      state.dagZoom = null;
      state.graphsMode = "dag";
      setTab("graphs");
      return;
    }
    const jumpKanbanEpic = e.target.closest("[data-jump-kanban-epic]");
    if (jumpKanbanEpic) {
      state.kanbanMode = "status";
      state.kanbanEpic = jumpKanbanEpic.dataset.jumpKanbanEpic;
      state.kanbanStream = "all";
      setTab("kanban");
      return;
    }
    const kgSelect = e.target.closest("[data-kg-select]");
    if (kgSelect) {
      state.kgSelectedNodeId = kgSelect.dataset.kgSelect;
      renderKnowledge();
      return;
    }
    const openPhaseBtn = e.target.closest("[data-open-phase]");
    if (openPhaseBtn) {
      state.chatHistoryOpen = false;
      await loadChatState(openPhaseBtn.dataset.openPhase);
      return;
    }
    const copyBtn = e.target.closest("[data-copy-path], [data-copy-text], [data-copy-msg-id]");
    if (copyBtn) {
      e.stopPropagation();
      const msgIdVal = copyBtn.dataset.copyMsgId || "";
      const txt = copyBtn.dataset.copyPath || copyBtn.dataset.copyText || msgIdVal;
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(txt).then(() => {
          if (msgIdVal) {
            showToast(t("toast.copied_msg_id", { id: txt }), "success");
          } else if (copyBtn.classList.contains("path-chip")) {
            showToast(t("toast.copied_value", { value: txt }), "success");
          } else {
            const orig = copyBtn.textContent;
            copyBtn.textContent = t("common.copied_bang");
            setTimeout(() => (copyBtn.textContent = orig), 1200);
          }
        });
      }
      return;
    }
  });
  document.addEventListener("keydown", (e) => {
    if ((e.key === "Enter" || e.key === " ") && e.target && e.target.classList && e.target.classList.contains("k-card") && e.target.dataset.openItem) {
      e.preventDefault();
      state.activeInspectorForm = null;
      openItemInspector(e.target.dataset.openItem);
    }
  });
  }

  // --- Live Server Refresh (In-Place, No Full-Screen Reload) ---
  function setAutoRefresh(enabled) {
    state.autoRefresh = Boolean(enabled);
    try {
      localStorage.setItem("eos-auto-refresh", state.autoRefresh ? "1" : "0");
    } catch (e) {}
    const topChk = document.getElementById("autoRefreshChk");
    if (topChk) topChk.checked = state.autoRefresh;
    const popChk = document.getElementById("popoutAutoRefreshChk");
    if (popChk) popChk.checked = state.autoRefresh;
    if (state.tab === "board") renderBoard();
  }

  async function refreshBoardLive() {
    if (!RUNTIME.board_api || !state.autoRefresh) return;
    if (state.isDragging) return;
    if (_HAS_DOCUMENT && document.hidden) return;
    if (inspectorDialog && inspectorDialog.open) return;
    const reqSeq = getFetchSeq();
    try {
      const headers = {};
      if (boardEtag) headers["If-None-Match"] = boardEtag;
      const res = await fetch(RUNTIME.board_api, { cache: "no-store", headers });
      checkResponseBootAndCsrf(res, null);
      if (res.status === 304 || !res.ok) return;
      const nextEtag = res.headers && typeof res.headers.get === "function" ? res.headers.get("ETag") : "";
      if (nextEtag) boardEtag = nextEtag;
      const nextBoard = await res.json();
      if (reqSeq !== getFetchSeq() || state.isDragging) return;
      const prevHash = SNAP.board && SNAP.board.board_hash;
      const nextHash = nextBoard && nextBoard.board_hash;
      if (prevHash !== nextHash) {
        const prevSnapCopy = { ...SNAP };
        SNAP.board = nextBoard;
        checkAndFireDesktopAlerts(prevSnapCopy, SNAP);
        rebuildSnapIndex(SNAP);
        updateHeader();
        if (state.tab === "board") renderBoard();
        else if (state.tab === "overview") renderOverview();
        else if (state.tab === "chronology") renderChronology();
      }
    } catch (e) {}
  }

  async function refreshSnapshot(force) {
    if (force) docCache.clear();
    if (!LIVE_API) return;
    if (!force && !state.autoRefresh) return;
    if (!force && state.isDragging) return;
    if (!force && _HAS_DOCUMENT && document.hidden) return;
    if (!force && inspectorDialog && inspectorDialog.open) return;
    if (!force && _HAS_DOCUMENT) {
      const smDlg = document.getElementById("streamManagerDialog");
      if (smDlg && smDlg.open) return;
    }
    const reqSeq = getFetchSeq();
    try {
      const url = force ? `${LIVE_API}?refresh=1` : LIVE_API;
      const headers = {};
      if (!force && snapshotEtag) headers["If-None-Match"] = snapshotEtag;
      const res = await fetch(url, { cache: "no-store", headers });
      checkResponseBootAndCsrf(res, null);
      if (res.status === 304 || !res.ok) return;
      const nextEtag = res.headers && typeof res.headers.get === "function" ? res.headers.get("ETag") : "";
      if (nextEtag) snapshotEtag = nextEtag;
      const next = await res.json();
      if (!force && (reqSeq !== getFetchSeq() || state.isDragging)) return;
      handleServerVersionPayload(next);
      const prevHash = SNAP.meta && SNAP.meta.snapshot_hash;
      const nextHash = next.meta && next.meta.snapshot_hash;
      const prevBoardHash = SNAP.board && SNAP.board.board_hash;
      const nextBoardHash = next.board && next.board.board_hash;
      if (force || prevHash !== nextHash || prevBoardHash !== nextBoardHash) {
        const prevSnapCopy = SNAP;
        const prevRepoId = SNAP.meta && SNAP.meta.repo_id;
        const nextRepoId = next.meta && next.meta.repo_id;
        if (prevRepoId && nextRepoId && prevRepoId !== nextRepoId) {
          resetRepoFocusState();
        }
        if (force || prevHash !== nextHash || prevBoardHash !== nextBoardHash) {
          state.worktreesRepo = null;
          state.worktreesError = "";
          state.finopsRepo = null;
          state.finopsError = "";
          state.autopilotRepo = null;
          state.autopilotError = "";
        }
        SNAP = next;
        if (!force) checkAndFireDesktopAlerts(prevSnapCopy, SNAP);
        rebuildSnapIndex(SNAP);
        syncQueueRevsFromSnapshot(SNAP);
        updateHeader();
        if (force || prevHash !== nextHash || ["board", "overview", "chronology"].includes(state.tab)) {
          renderActiveTab();
        }
      }
    } catch (e) {}
  }

  // --- Command Palette (⌘K / Ctrl+K) ---
  function initCommandPalette() {
    const dlg = document.getElementById("cmdPalette");
    const input = document.getElementById("cmdPaletteInput");
    const listEl = document.getElementById("cmdPaletteList");
    const openBtn = document.getElementById("cmdPaletteBtn");
    if (!dlg || !input || !listEl) return;

    let activeIdx = 0;
    let currentRows = [];

    function buildEntries(query) {
      const q = (query || "").trim();
      const rows = [];
      const actions = [
        { badge: "action", title: t("palette.action_dag_map"), sub: t("palette.sub_dag_map"), run: () => { state.dagAutoFollow = false; state.dagEpic = "all"; state.dagZoom = null; state.graphsMode = "dag"; setTab("graphs"); } },
        { badge: "action", title: t("palette.action_kg"), sub: t("palette.sub_kg"), run: () => { state.graphsMode = "knowledge"; setTab("graphs"); } },
        { badge: "action", title: t("palette.action_audit"), sub: t("palette.sub_audit"), run: () => setTab("audit") },
        { badge: "action", title: t("palette.action_bugs"), sub: t("palette.sub_bugs"), run: () => { state.kanbanMode = "status"; state.kanbanQuickFilter = "bugs"; state.kanbanHideDone = true; setTab("kanban"); } },
        { badge: "action", title: t("palette.action_ready"), sub: t("palette.sub_ready"), run: () => { state.kanbanMode = "status"; state.kanbanQuickFilter = "ready"; state.kanbanHideDone = true; setTab("kanban"); } },
        { badge: "action", title: t("palette.action_chat"), sub: t("palette.sub_chat"), run: () => { state.chatOpen = true; renderChat(); } },
        ...(RUNTIME.recall_api ? [{ badge: "action", title: t("recall.title"), sub: t("recall.subtitle"), run: () => toggleRecallDrawer(true) }] : []),
        { badge: "action", title: t("palette.action_theme"), sub: t("palette.sub_theme"), run: () => {
          const cur = document.querySelector('meta[name="color-scheme"]')?.content || "system";
          applyTheme(cur === "dark" ? "light" : "dark", true);
        } },
      ];
      if (isMultiRepoMode()) {
        actions.push({ badge: "action", title: t("palette.action_portfolio"), sub: t("palette.sub_portfolio"), run: () => openPortfolioDrawer() });
      }
      if (RUNTIME.writable) {
        actions.unshift({ badge: "bug", title: t("palette.action_report_bug"), sub: t("palette.sub_report_bug"), run: () => openQuickAddModal({ defaultKind: "bug" }) });
        actions.push({ badge: "action", title: t("palette.action_quick_add"), sub: t("palette.sub_quick_add"), run: () => openQuickAddModal({ defaultKind: "card" }) });
      }
      if (LIVE_API) {
        actions.push({ badge: "action", title: t("palette.action_refresh"), sub: t("palette.sub_refresh"), run: () => refreshSnapshot(true) });
      }
      if (hasBoardTab()) {
        actions.push({ badge: "action", title: t("palette.action_board"), sub: t("palette.sub_board"), run: () => setTab("board") });
        actions.push({ badge: "action", title: t("trust.modal_title"), sub: t("palette.sub_governance"), run: () => openGovernanceModal() });
      }
      getEnabledModules().forEach((modName) => {
        actions.push({
          badge: "module",
          title: `${t("palette.module_prefix")}: ${formatModuleLabel(modName)}`,
          sub: t("palette.sub_module", { module: modName }),
          run: () => { state.activeModule = modName; setTab("module"); },
        });
      });
      actions.push({ badge: "action", title: t("palette.action_chronology"), sub: t("palette.sub_chronology"), run: () => setTab("chronology") });
      actions.push({ badge: "export", title: t("export.copy_png"), sub: t("palette.sub_copy_png", { tab: state.tab }), run: () => {
        const repoId = (SNAP.meta && SNAP.meta.repo_id) || "repo";
        copyPngWithGesture(() => captureActiveTabPngBlob({ fullGraph: false }), `eos-${repoId}-${state.tab}.png`, state.tab);
      } });
      if ((state.tab === "dag" || (state.tab === "graphs" && state.graphsMode !== "knowledge")) && getActiveGraphSvgElement()) {
        actions.push({ badge: "export", title: t("palette.action_copy_full_dag_png"), sub: t("palette.sub_copy_full_dag_png"), run: () => {
          const repoId = (SNAP.meta && SNAP.meta.repo_id) || "repo";
          copyPngWithGesture(() => captureActiveTabPngBlob({ fullGraph: true }), `eos-${repoId}-dag-full.png`, "graphs");
        } });
      }
      if (getActiveGraphSvgElement()) {
        actions.push({ badge: "export", title: t("export.download_svg"), sub: t("palette.sub_download_svg", { tab: state.tab }), run: () => downloadActiveGraphSvg() });
      }
      actions.push({ badge: "export", title: t("export.json"), sub: t("palette.sub_export_json", { tab: state.tab }), run: () => exportTabJson(state.tab) });
      actions.push({ badge: "export", title: t("export.markdown"), sub: t("palette.sub_export_md", { tab: state.tab }), run: () => exportTabMarkdown(state.tab) });
      actions.push({ badge: "export", title: t("export.full_snapshot"), sub: t("palette.sub_full_snapshot"), run: () => exportFullSnapshotJson() });

      actions.forEach((a) => {
        if (!q || matchesQuery(`${a.title} ${a.sub} ${a.badge}`, q)) rows.push(a);
      });

      getSortedEpics(SNAP.epics || [], "newest")
        .filter((e) => !q || matchesQuery(`${e.id} ${e.title} ${e.stream_title}`, q))
        .slice(0, q ? 8 : 5)
        .forEach((e) => {
          rows.push({
            badge: "epic",
            title: `${e.id} — ${e.title}`,
            sub: `${e.stream_title} · ${statusLabel(e.health)} · ${t("progress_map.done_count", { done: e.status_summary?.done || 0, total: e.status_summary?.total || 0 })}`,
            run: () => { state.epicsAutoFollow = false; state.selectedEpicId = e.id; state.selectedSpecKey = "master"; setTab("epics"); },
          });
        });

      (SNAP.items || [])
        .filter((it) => !q ? (it.claimed || it.is_bug) : matchesQuery(`${it.id} ${it.title} ${it.epic_id} ${(it.tags || []).join(" ")} ${it.is_bug ? "bug " + (it.severity || "") : ""}`, q))
        .sort((a, b) => (Boolean(b.claimed) - Boolean(a.claimed)) || (severityRank(a) - severityRank(b)) || compareDates(a.updated_at, b.updated_at, "desc", { num: epicNumOf(a), key: a.id }, { num: epicNumOf(b), key: b.id }))
        .slice(0, q ? 12 : 6)
        .forEach((it) => {
          rows.push({
            badge: it.is_bug ? "bug" : it.claimed ? "claimed" : "card",
            title: `${it.id}: ${it.title}`,
            sub: `${it.epic_id || it.stream_title} · ${statusLabel(it.effective_status)}${it.severity ? " · " + it.severity : ""}`,
            run: () => { state.activeInspectorForm = null; openItemInspector(it.uid); },
          });
        });

      if (q) {
        (SNAP.decisions || [])
          .filter((d) => matchesQuery(`${d.id} ${d.title} ${d.epic_id} ${d.summary}`, q))
          .slice(0, 6)
          .forEach((d) => {
            rows.push({
              badge: "decision",
              title: `${d.id}: ${d.title}`,
              sub: `${d.epic_id}${d.date ? " · " + d.date : ""}`,
              run: () => openDecisionInspector(d.uid),
            });
          });
      }
      return rows;
    }

    function renderList() {
      currentRows = buildEntries(input.value);
      if (activeIdx >= currentRows.length) activeIdx = Math.max(0, currentRows.length - 1);
      if (!currentRows.length) {
        listEl.innerHTML = `<div class="empty-state">${esc(t("palette.empty"))}</div>`;
        return;
      }
      listEl.innerHTML = currentRows
        .map((r, idx) => {
          const pillCls = r.badge === "bug" ? "pill-bug" : r.badge === "claimed" ? "pill-claimed" : "pill-mono";
          return `<button type="button" class="cmd-row ${idx === activeIdx ? "is-active" : ""}" role="option" aria-selected="${idx === activeIdx}" data-cmd-idx="${idx}">
            <div class="cmd-row-main">
              <div class="cmd-row-title">${esc(r.title)}</div>
              <div class="cmd-row-sub">${esc(r.sub)}</div>
            </div>
            <span class="pill ${pillCls}">${esc(r.badge)}</span>
          </button>`;
        })
        .join("");
    }

    function runRow(idx) {
      const row = currentRows[idx];
      if (!row) return;
      if (dlg.open) dlg.close();
      row.run();
    }

    function openPalette() {
      input.value = "";
      activeIdx = 0;
      renderList();
      if (typeof dlg.showModal === "function") {
        if (!dlg.open) dlg.showModal();
      } else {
        dlg.setAttribute("open", "");
      }
      input.focus();
    }

    if (openBtn) openBtn.addEventListener("click", openPalette);
    input.addEventListener("input", () => {
      activeIdx = 0;
      renderList();
    });
    input.addEventListener("keydown", (e) => {
      if (e.key === "ArrowDown") {
        e.preventDefault();
        if (currentRows.length) {
          activeIdx = (activeIdx + 1) % currentRows.length;
          renderList();
          const activeEl = listEl.querySelector(".cmd-row.is-active");
          if (activeEl) activeEl.scrollIntoView({ block: "nearest" });
        }
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        if (currentRows.length) {
          activeIdx = (activeIdx - 1 + currentRows.length) % currentRows.length;
          renderList();
          const activeEl = listEl.querySelector(".cmd-row.is-active");
          if (activeEl) activeEl.scrollIntoView({ block: "nearest" });
        }
      } else if (e.key === "Enter") {
        e.preventDefault();
        runRow(activeIdx);
      }
    });
    listEl.addEventListener("click", (e) => {
      const btn = e.target.closest("[data-cmd-idx]");
      if (btn) runRow(parseInt(btn.dataset.cmdIdx, 10));
    });
    document.addEventListener("keydown", (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        if (dlg.open) dlg.close();
        else openPalette();
      }
    });
  }

  // --- Bootstrap ---
  function init() {
    let bootLocale = null;
    try {
      bootLocale = _tryNormalizeLocale(localStorage.getItem("eos-ui-locale"));
    } catch (_err) {}
    if (!bootLocale) bootLocale = detectBrowserLocale();
    const bootMeta = getLocaleMeta(bootLocale);
    _applyDocumentLocaleAttrs(bootMeta);
    const bundles = _HAS_WINDOW && window.__EOS_I18N_BUNDLES__ && typeof window.__EOS_I18N_BUNDLES__ === "object"
      ? window.__EOS_I18N_BUNDLES__
      : null;
    if (bootLocale !== "en" && bundles && bundles[bootLocale] && typeof bundles[bootLocale] === "object") {
      _i18nCatalogs.set(bootLocale, bundles[bootLocale]);
      _currentLocale = bootLocale;
    }
    applyStaticI18n();

    rebuildSnapIndex(SNAP);
    initTheme();
    initDialogFallback();
    initCommandPalette();
    initExportMenu();

    const serverReloadBtn = document.getElementById("serverReloadBtn");
    if (serverReloadBtn) {
      serverReloadBtn.addEventListener("click", () => window.location.reload());
    }
    const serverRestartDismissBtn = document.getElementById("serverRestartDismissBtn");
    if (serverRestartDismissBtn) {
      serverRestartDismissBtn.addEventListener("click", () => {
        const banner = document.getElementById("serverRestartBanner");
        if (banner) {
          if (banner.dataset.reloadVersion) {
            state.dismissedReloadVersion = banner.dataset.reloadVersion;
          }
          banner.hidden = true;
        }
      });
    }

    document.querySelectorAll(".tab-btn").forEach((btn) => {
      btn.addEventListener("click", () => setTab(btn.dataset.tab));
    });

    const globalSearch = document.getElementById("globalSearch");
    const globalSearchClear = document.getElementById("globalSearchClear");
    const globalSearchKbd = document.getElementById("globalSearchKbd");
    const syncSearchChrome = () => {
      const hasVal = Boolean(globalSearch.value);
      if (globalSearchClear) globalSearchClear.hidden = !hasVal;
      if (globalSearchKbd) globalSearchKbd.hidden = hasVal;
    };
    const debouncedGlobalRender = debounce(() => renderActiveTab(), 120);
    globalSearch.addEventListener("input", (e) => {
      state.globalQuery = e.target.value;
      syncSearchChrome();
      debouncedGlobalRender();
    });
    if (globalSearchClear) {
      globalSearchClear.addEventListener("click", () => {
        globalSearch.value = "";
        state.globalQuery = "";
        syncSearchChrome();
        renderActiveTab();
        globalSearch.focus();
      });
    }
    globalSearch.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && globalSearch.value) {
        globalSearch.value = "";
        state.globalQuery = "";
        syncSearchChrome();
        renderActiveTab();
      }
    });
    syncSearchChrome();
    document.addEventListener("keydown", (e) => {
      if (e.key === "/" && document.activeElement !== globalSearch && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)) {
        e.preventDefault();
        globalSearch.focus();
      }
    });

    document.getElementById("refreshBtn").addEventListener("click", () => refreshSnapshot(true));
    const arChkInit = document.getElementById("autoRefreshChk");
    if (arChkInit) {
      arChkInit.checked = Boolean(state.autoRefresh);
      arChkInit.addEventListener("change", () => setAutoRefresh(arChkInit.checked));
    }
    const popArChkInit = document.getElementById("popoutAutoRefreshChk");
    if (popArChkInit) {
      popArChkInit.checked = Boolean(state.autoRefresh);
      popArChkInit.addEventListener("change", () => setAutoRefresh(popArChkInit.checked));
    }
    const popoutTabBtn = document.getElementById("popoutTabBtn");
    if (popoutTabBtn) {
      popoutTabBtn.addEventListener("click", () => popOutTab(getActivePopoutTabId()));
    }
    const dockBackBtn = document.getElementById("dockBackBtn");
    if (dockBackBtn) {
      dockBackBtn.addEventListener("click", () => dockBack(state.popoutTabId || getActivePopoutTabId()));
    }
    document.getElementById("quickAddBtn").addEventListener("click", () => openQuickAddModal());
    const alertsToggleBtn = document.getElementById("alertsToggleBtn");
    if (alertsToggleBtn) alertsToggleBtn.addEventListener("click", () => toggleDesktopAlerts());
    const settingsBtn = document.getElementById("settingsBtn");
    if (settingsBtn) settingsBtn.addEventListener("click", () => openSettingsModal());
    const chatSettingsBtn = document.getElementById("chatSettingsBtn");
    if (chatSettingsBtn) chatSettingsBtn.addEventListener("click", () => openSettingsModal());
    const chatHistoryBtn = document.getElementById("chatHistoryBtn");
    if (chatHistoryBtn) {
      chatHistoryBtn.addEventListener("click", () => {
        state.chatHistoryOpen = !state.chatHistoryOpen;
        renderChatHistoryPanel();
      });
    }
    const chatNewPhaseBtn = document.getElementById("chatNewPhaseBtn");
    if (chatNewPhaseBtn) chatNewPhaseBtn.addEventListener("click", () => startNewChatPhase());
    const chatToggleBtn = document.getElementById("chatToggleBtn");
    if (chatToggleBtn) chatToggleBtn.addEventListener("click", () => toggleChatDrawer());
    const chatFabBtn = document.getElementById("chatFabBtn");
    if (chatFabBtn) chatFabBtn.addEventListener("click", () => toggleChatDrawer());
    const chatFabHideBtn = document.getElementById("chatFabHideBtn");
    if (chatFabHideBtn) {
      chatFabHideBtn.addEventListener("click", (ev) => {
        ev.stopPropagation();
        setChatFabHidden(true);
        showToast(t("chat.fab_hidden_toast"), "info");
      });
    }
    syncChatFabVisibility();
    const chatCloseBtn = document.getElementById("chatCloseBtn");
    if (chatCloseBtn) {
      chatCloseBtn.addEventListener("click", () => toggleChatDrawer(false));
    }
    const recallToggleBtn = document.getElementById("recallToggleBtn");
    if (recallToggleBtn) recallToggleBtn.addEventListener("click", () => toggleRecallDrawer());
    const recallCloseBtn = document.getElementById("recallCloseBtn");
    if (recallCloseBtn) recallCloseBtn.addEventListener("click", () => toggleRecallDrawer(false));
    const recallForm = document.getElementById("recallForm");
    if (recallForm) {
      recallForm.addEventListener("submit", (ev) => {
        ev.preventDefault();
        const inp = document.getElementById("recallSearchInput");
        state.recallQuery = inp ? inp.value : "";
        fetchRecallResults(true);
      });
    }
    const recallNoDecayChk = document.getElementById("recallNoDecayChk");
    if (recallNoDecayChk) {
      recallNoDecayChk.addEventListener("change", () => {
        state.recallNoDecay = Boolean(recallNoDecayChk.checked);
        if (state.recallQuery && state.recallQuery.trim()) fetchRecallResults(true);
      });
    }
    const recallEpicSel = document.getElementById("recallEpicSelect");
    if (recallEpicSel) {
      recallEpicSel.addEventListener("change", () => {
        state.recallEpic = recallEpicSel.value || "all";
        if (state.recallQuery && state.recallQuery.trim()) fetchRecallResults(true);
      });
    }
    document.getElementById("chatForm").addEventListener("submit", (ev) => {
      ev.preventDefault();
      const input = document.getElementById("chatInput");
      const val = input.value;
      input.value = "";
      sendChatMessage(val);
    });

    const collapseAllBtn = document.getElementById("tabCollapseAllBtn");
    if (collapseAllBtn) {
      collapseAllBtn.addEventListener("click", () => {
        const panelEl = document.getElementById(`panel-${state.tab}`);
        const items = getActiveTabCollapsibleContainers(panelEl);
        if (!items.length) return;
        const allCollapsed = items.every((it) => it.container.classList.contains("is-collapsed-pane"));
        const nextCollapsed = !allCollapsed;
        if (!state.collapsedPanes) state.collapsedPanes = {};
        items.forEach(({ container, headerEl, key }) => {
          container.classList.toggle("is-collapsed-pane", nextCollapsed);
          if (nextCollapsed) state.collapsedPanes[key] = true;
          else delete state.collapsedPanes[key];
          const tBtn = headerEl.querySelector(":scope > .pane-collapse-btn");
          if (tBtn) {
            tBtn.setAttribute("aria-expanded", nextCollapsed ? "false" : "true");
            tBtn.setAttribute("aria-label", nextCollapsed ? t("common.expand_section") : t("common.collapse_section"));
            tBtn.title = nextCollapsed ? t("common.expand_section") : t("common.collapse_section");
          }
        });
        saveCollapsedPanes();
        updateCollapseAllButton();
      });
    }

    _ensureSyncChannel();
    if (_HAS_WINDOW) {
      window.addEventListener("storage", (ev) => {
        if (!ev) return;
        if (ev.key === SYNC_STORAGE_KEY && ev.newValue) {
          handleSyncMessage(ev.newValue);
        } else if (ev.key === "eos-ui-locale" && ev.newValue) {
          void setLocale(ev.newValue, { persist: false, broadcast: false, silent: true });
        }
      });
    }

    let popoutTabParam = null;
    try {
      const qs = new URLSearchParams(window.location.search || "");
      popoutTabParam = resolvePopoutTabId(qs.get("popout"));
    } catch (_err) {}

    syncQueueRevsFromSnapshot(SNAP);
    if (isDesktopAlertsActive()) seedCurrentDesktopAlertEvents(SNAP);
    updateHeader();
    const hashTab = (window.location.hash || "").replace(/^#/, "");
    if (popoutTabParam) {
      state.isPopout = true;
      state.popoutTabId = popoutTabParam;
      if (_HAS_DOCUMENT && document.body) {
        document.body.classList.add("eos-popout");
      }
      setTab(popoutTabParam, false);
      syncPopoutIndicators();
      broadcastSyncEvent("popout-opened", { tabId: popoutTabParam });
      if (_HAS_WINDOW) {
        const notifyPopoutClosed = () => {
          if (!state._dockBackSent) {
            broadcastSyncEvent("popout-closed", { tabId: popoutTabParam });
          }
        };
        window.addEventListener("beforeunload", notifyPopoutClosed);
        window.addEventListener("pagehide", notifyPopoutClosed);
      }
    } else {
      setTab(hashTab || "overview", false);
    }
    if (bootLocale && bootLocale !== _currentLocale) {
      void setLocale(bootLocale, { persist: false, broadcast: false });
    }
    window.addEventListener("hashchange", () => {
      const h = (window.location.hash || "").replace(/^#/, "");
      if (h && h !== state.tab) setTab(h, false);
    });

    if (RUNTIME.autopilot_status_api) {
      const apPill = _HAS_DOCUMENT ? document.getElementById("autopilotStatusPill") : null;
      if (apPill && !apPill.dataset.boundAutopilotPill) {
        apPill.dataset.boundAutopilotPill = "1";
        apPill.addEventListener("click", () => {
          state.activeModule = "autopilot";
          setTab("module");
        });
      }
      void fetchAutopilotStatus(false);
    }

    if (LIVE_API) {
      document.addEventListener("visibilitychange", () => {
        if (!document.hidden && state.autoRefresh) {
          refreshSnapshot(false);
        }
      });
      setInterval(() => {
        if (!document.hidden) refreshSnapshot(false);
      }, 5000);
      if (RUNTIME.board_api) {
        setInterval(() => {
          if (!document.hidden && (state.tab === "board" || state.tab === "overview")) refreshBoardLive();
        }, 3000);
      }
      if (RUNTIME.autopilot_status_api) {
        setInterval(() => {
          if (!document.hidden && state.autoRefresh && state.tab === "module" && state.activeModule === "autopilot") {
            void fetchAutopilotStatus(true);
          }
        }, 5000);
      }
    }
  }

  // --- Worktree Health & IDE Interop + Attempts/Rewind + FinOps Leaderboard (EPIC_024_WKT & EPIC_023_TOP) ---
  function _makeSafeEl(tag, className, text) {
    const el = document.createElement(tag);
    if (className) el.className = className;
    if (text !== undefined && text !== null) el.textContent = String(text);
    return el;
  }

  function formatWorktreeProviderLabel(provider) {
    const p = String(provider || "manual").toLowerCase();
    if (p === "antigravity") return t("worktree.provider_antigravity");
    if (p === "claude-code" || p === "claude") return t("worktree.provider_claude_code");
    if (p === "cursor") return t("worktree.provider_cursor");
    if (p === "devin") return t("worktree.provider_devin");
    if (p === "eos") return t("worktree.provider_eos");
    return t("worktree.provider_manual");
  }

  function formatWorktreeMergeStatus(status) {
    const s = String(status || "").toLowerCase();
    if (s === "primary") return { label: t("worktree.status_primary"), cls: "pill-mono" };
    if (s === "clean_merged") return { label: t("worktree.status_clean_merged"), cls: "pill-ready" };
    if (s === "dirty") return { label: t("worktree.status_dirty"), cls: "pill-danger" };
    if (s === "prunable") return { label: t("worktree.status_prunable"), cls: "pill-deferred" };
    return { label: t("worktree.status_unmerged"), cls: "pill-held" };
  }

  async function fetchWorktreesData(force) {
    if (!RUNTIME.worktrees_api) return null;
    const activeRepo = getActiveRepoId();
    if (!force && state.worktreesData && state.worktreesRepo === activeRepo) {
      return state.worktreesData;
    }
    if (state.worktreesLoading) return null;
    state.worktreesLoading = true;
    state.worktreesError = "";
    try {
      const res = await fetch(RUNTIME.worktrees_api, { cache: "no-store" });
      const data = await res.json();
      if (!res.ok || !data || data.ok === false) {
        state.worktreesError = (data && data.message) || t("worktree.load_failed");
        return null;
      }
      state.worktreesData = data;
      state.worktreesRepo = activeRepo;
      return data;
    } catch (_err) {
      state.worktreesError = t("worktree.load_failed");
      return null;
    } finally {
      state.worktreesLoading = false;
      const oHost = _HAS_DOCUMENT ? document.getElementById("overviewWorktreeHost") : null;
      if (oHost && state.tab === "overview") mountWorktreeHealthSection(oHost, { defaultOpen: false, skipFetch: true });
      if (_HAS_DOCUMENT && state.tab === "overview") {
        const aeHost = document.getElementById("overviewActiveEpicsHost");
        if (aeHost) {
          aeHost.innerHTML = renderActiveEpicsProgressPanelHtml(SNAP, {
            worktreesData: state.worktreesData,
            expandedEpics: state.expandedOverviewEpics,
          });
          applyCollapsiblePanes(document.getElementById("panel-overview"));
        }
        const pmHost = document.getElementById("overviewProgressMapHost");
        if (pmHost && _HAS_WINDOW && typeof window.__EOS_RENDER_PROGRESS_MAP__ === "function") {
          try {
            window.__EOS_RENDER_PROGRESS_MAP__(pmHost, SNAP, {
              esc,
              openItemInspector,
              setTab,
            });
          } catch (e) {}
        }
      }
      const bHost = _HAS_DOCUMENT ? document.getElementById("boardWorktreeHost") : null;
      if (bHost && state.tab === "board") mountWorktreeHealthSection(bHost, { defaultOpen: true, skipFetch: true });
    }
  }

  async function runWorktreesGc(confirm) {
    if (!RUNTIME.worktrees_gc_api) return null;
    try {
      const { res, data } = await apiPostJson(RUNTIME.worktrees_gc_api, { confirm: Boolean(confirm) });
      if (!res.ok || !data || data.ok === false) {
        showToast((data && data.message) || t("worktree.gc_failed"), "error");
        return null;
      }
      state.worktreesGcResult = data;
      state.worktreesGcConfirmOpen = false;
      const eligCount = Array.isArray(data.eligible) ? data.eligible.length : 0;
      const remCount = Array.isArray(data.removed) ? data.removed.length : 0;
      const skipCount = Array.isArray(data.skipped) ? data.skipped.length : 0;
      if (data.dry_run) {
        showToast(t("worktree.gc_dry_result", { eligible: eligCount, skipped: skipCount }), "info");
      } else {
        showToast(t("worktree.gc_done_result", { removed: remCount, skipped: skipCount }), "ok");
        state.worktreesData = null;
        await fetchWorktreesData(true);
      }
      const oHost = _HAS_DOCUMENT ? document.getElementById("overviewWorktreeHost") : null;
      if (oHost && state.tab === "overview") mountWorktreeHealthSection(oHost, { defaultOpen: true, skipFetch: true });
      const bHost = _HAS_DOCUMENT ? document.getElementById("boardWorktreeHost") : null;
      if (bHost && state.tab === "board") mountWorktreeHealthSection(bHost, { defaultOpen: true, skipFetch: true });
      return data;
    } catch (_err) {
      showToast(t("worktree.gc_failed"), "error");
      return null;
    }
  }

  function renderWorktreeHealthDom(hostEl, data, opts) {
    if (!hostEl || !_HAS_DOCUMENT) return;
    const options = opts && typeof opts === "object" ? opts : {};
    while (hostEl.firstChild) hostEl.removeChild(hostEl.firstChild);

    const details = _makeSafeEl("details", "wt-health-details");
    const wtSummaryObj = (data && data.summary) || {};
    const hasAlert = Number(wtSummaryObj.dirty || 0) > 0 || Number(wtSummaryObj.split_brain || 0) > 0 || Number(wtSummaryObj.unmerged || 0) > 0;
    if (options.defaultOpen || hasAlert || Boolean(options.gcResult) || Boolean(options.gcConfirmOpen)) {
      details.open = true;
    }

    const summaryEl = _makeSafeEl("summary", "wt-health-summary");
    const leftSummary = _makeSafeEl("span", "dirty-diff-summary-left");
    leftSummary.appendChild(_makeSafeEl("span", "dirty-diff-summary-caret", "▸"));
    leftSummary.appendChild(_makeSafeEl("span", "", `🌿 ${t("worktree.panel_title")}`));
    summaryEl.appendChild(leftSummary);

    const chipsWrap = _makeSafeEl("div", "wt-summary-chips");
    if (!RUNTIME.worktrees_api && !data) {
      chipsWrap.appendChild(_makeSafeEl("span", "pill", t("audit.live_server_required")));
    } else if (data && data.summary) {
      const s = data.summary;
      chipsWrap.appendChild(_makeSafeEl("span", "pill", t("worktree.summary_total", { count: Number(s.total || 0) })));
      chipsWrap.appendChild(_makeSafeEl("span", "pill", t("worktree.summary_linked", { count: Number(s.linked || 0) })));
      if (Number(s.dirty || 0) > 0) {
        chipsWrap.appendChild(_makeSafeEl("span", "pill pill-danger", t("worktree.summary_dirty", { count: Number(s.dirty) })));
      }
      if (Number(s.unmerged || 0) > 0) {
        chipsWrap.appendChild(_makeSafeEl("span", "pill pill-held", t("worktree.summary_unmerged", { count: Number(s.unmerged) })));
      }
      if (Number(s.split_brain || 0) > 0) {
        chipsWrap.appendChild(_makeSafeEl("span", "pill pill-danger", t("worktree.summary_split_brain", { count: Number(s.split_brain) })));
      }
      if (Number(s.gc_eligible || 0) > 0) {
        chipsWrap.appendChild(_makeSafeEl("span", "pill pill-ready", t("worktree.summary_gc_eligible", { count: Number(s.gc_eligible) })));
      }
    } else if (options.loading) {
      chipsWrap.appendChild(_makeSafeEl("span", "pill", t("worktree.loading")));
    }
    summaryEl.appendChild(chipsWrap);
    details.appendChild(summaryEl);

    const bodyEl = _makeSafeEl("div", "wt-health-body");
    if (!RUNTIME.worktrees_api && !data) {
      bodyEl.appendChild(_makeSafeEl("div", "dirty-diff-banner is-warn", t("worktree.live_required")));
      details.appendChild(bodyEl);
      hostEl.appendChild(details);
      return;
    }

    if (options.loading && !data) {
      bodyEl.appendChild(_makeSafeEl("div", "replay-preview-loading", t("worktree.loading")));
      details.appendChild(bodyEl);
      hostEl.appendChild(details);
      return;
    }

    if (options.error && !data) {
      bodyEl.appendChild(_makeSafeEl("div", "dirty-diff-banner is-danger", String(options.error)));
      details.appendChild(bodyEl);
      hostEl.appendChild(details);
      return;
    }

    const wts = (data && Array.isArray(data.worktrees)) ? data.worktrees : [];
    const gcEligibleCount = Number(wtSummaryObj.gc_eligible || 0);

    const toolbar = _makeSafeEl("div", "wt-toolbar");
    const actionBar = _makeSafeEl("div", "wt-actions-bar");
    if (typeof options.onRefresh === "function") {
      const refBtn = _makeSafeEl("button", "btn btn-sm", `↻ ${t("common.refresh")}`);
      refBtn.type = "button";
      refBtn.addEventListener("click", () => options.onRefresh());
      actionBar.appendChild(refBtn);
    }
    if (RUNTIME.writable && RUNTIME.worktrees_gc_api && typeof options.onDryRunGc === "function") {
      const dryBtn = _makeSafeEl("button", "btn btn-sm", t("worktree.gc_dry_run_btn"));
      dryBtn.type = "button";
      dryBtn.id = "wtGcDryRunBtn";
      dryBtn.addEventListener("click", () => options.onDryRunGc());
      actionBar.appendChild(dryBtn);
      if (gcEligibleCount > 0 && typeof options.onRequestConfirmGc === "function") {
        const cleanBtn = _makeSafeEl("button", "btn btn-sm btn-danger", t("worktree.gc_confirm_btn", { count: gcEligibleCount }));
        cleanBtn.type = "button";
        cleanBtn.id = "wtGcConfirmBtn";
        cleanBtn.addEventListener("click", () => options.onRequestConfirmGc());
        actionBar.appendChild(cleanBtn);
      }
    }
    toolbar.appendChild(actionBar);
    bodyEl.appendChild(toolbar);

    if (options.gcConfirmOpen && gcEligibleCount > 0 && RUNTIME.writable && RUNTIME.worktrees_gc_api) {
      const confirmBox = _makeSafeEl("div", "wt-gc-confirm-box");
      confirmBox.appendChild(_makeSafeEl("span", "", t("worktree.gc_confirm_prompt", { count: gcEligibleCount })));
      const btns = _makeSafeEl("div", "wt-actions-bar");
      const applyBtn = _makeSafeEl("button", "btn btn-sm btn-danger", t("worktree.gc_confirm_apply"));
      applyBtn.type = "button";
      applyBtn.addEventListener("click", () => { if (typeof options.onConfirmGc === "function") options.onConfirmGc(); });
      const cancelBtn = _makeSafeEl("button", "btn btn-sm", t("common.cancel"));
      cancelBtn.type = "button";
      cancelBtn.addEventListener("click", () => { if (typeof options.onCancelConfirmGc === "function") options.onCancelConfirmGc(); });
      btns.appendChild(applyBtn);
      btns.appendChild(cancelBtn);
      confirmBox.appendChild(btns);
      bodyEl.appendChild(confirmBox);
    }

    if (options.gcResult) {
      const gcr = options.gcResult;
      const eligN = Array.isArray(gcr.eligible) ? gcr.eligible.length : 0;
      const remN = Array.isArray(gcr.removed) ? gcr.removed.length : 0;
      const skipN = Array.isArray(gcr.skipped) ? gcr.skipped.length : 0;
      const msg = gcr.dry_run
        ? t("worktree.gc_dry_result", { eligible: eligN, skipped: skipN })
        : t("worktree.gc_done_result", { removed: remN, skipped: skipN });
      bodyEl.appendChild(_makeSafeEl("div", gcr.dry_run ? "dirty-diff-banner is-ok" : "dirty-diff-banner is-ok", msg));
    }

    if (!wts.length) {
      bodyEl.appendChild(_makeSafeEl("div", "empty-state", t("worktree.empty")));
    } else {
      const tableWrap = _makeSafeEl("div", "board-table-wrap");
      const table = _makeSafeEl("table", "data-table");
      const thead = document.createElement("thead");
      const headRow = document.createElement("tr");
      [
        t("worktree.col_provider"),
        t("worktree.col_path"),
        t("worktree.col_branch"),
        t("worktree.col_merge"),
        t("worktree.col_warnings"),
        t("worktree.col_card"),
      ].forEach((colLabel) => {
        headRow.appendChild(_makeSafeEl("th", "", colLabel));
      });
      thead.appendChild(headRow);
      table.appendChild(thead);

      const tbody = document.createElement("tbody");
      wts.forEach((wt) => {
        const tr = document.createElement("tr");

        const tdProv = document.createElement("td");
        tdProv.appendChild(_makeSafeEl("span", "pill pill-mono", formatWorktreeProviderLabel(wt.provider)));
        tr.appendChild(tdProv);

        const tdPath = document.createElement("td");
        const pathCode = _makeSafeEl("code", "wt-path-code", String(wt.display_path || wt.path || ""));
        pathCode.setAttribute("dir", "ltr");
        pathCode.title = String(wt.path || wt.display_path || "");
        tdPath.appendChild(pathCode);
        tr.appendChild(tdPath);

        const tdBranch = document.createElement("td");
        if (wt.detached) {
          tdBranch.appendChild(_makeSafeEl("span", "pill pill-held", t("worktree.detached_head")));
        } else {
          const brCode = _makeSafeEl("code", "wt-branch-code", String(wt.branch || "HEAD"));
          brCode.setAttribute("dir", "ltr");
          brCode.title = String(wt.branch || "");
          tdBranch.appendChild(brCode);
        }
        if (wt.head_short) {
          tdBranch.appendChild(document.createTextNode(" "));
          const shaCode = _makeSafeEl("code", "wt-sha-code", String(wt.head_short));
          shaCode.setAttribute("dir", "ltr");
          tdBranch.appendChild(shaCode);
        }
        tr.appendChild(tdBranch);

        const tdMerge = document.createElement("td");
        const mInfo = formatWorktreeMergeStatus(wt.merge_status);
        tdMerge.appendChild(_makeSafeEl("span", `pill ${mInfo.cls}`, mInfo.label));
        tr.appendChild(tdMerge);

        const tdWarn = document.createElement("td");
        const warnWrap = _makeSafeEl("div", "wt-summary-chips");
        if (wt.split_brain_eos_diff) {
          warnWrap.appendChild(_makeSafeEl("span", "pill pill-danger", `⚠ ${t("worktree.split_brain_badge")}`));
        }
        if (Number(wt.dirty_files || 0) > 0) {
          warnWrap.appendChild(_makeSafeEl("span", "pill pill-danger", t("worktree.dirty_files_badge", { count: Number(wt.dirty_files) })));
        }
        if (Number(wt.ahead_commits || 0) > 0) {
          warnWrap.appendChild(_makeSafeEl("span", "pill pill-held", t("worktree.ahead_badge", { count: Number(wt.ahead_commits) })));
        }
        if (wt.locked) {
          warnWrap.appendChild(_makeSafeEl("span", "pill pill-mono", t("worktree.locked_badge")));
        }
        if (!warnWrap.firstChild) {
          warnWrap.appendChild(_makeSafeEl("span", "", "—"));
        }
        tdWarn.appendChild(warnWrap);
        tr.appendChild(tdWarn);

        const tdCard = document.createElement("td");
        const bc = wt.bound_card;
        if (bc && bc.uid) {
          const cBtn = _makeSafeEl("button", "btn btn-sm", String(bc.id || bc.uid));
          cBtn.type = "button";
          cBtn.title = String(bc.title || bc.uid);
          cBtn.addEventListener("click", () => openItemInspector(bc.uid));
          tdCard.appendChild(cBtn);
        } else {
          tdCard.appendChild(_makeSafeEl("span", "", "—"));
        }
        tr.appendChild(tdCard);

        tbody.appendChild(tr);
      });
      table.appendChild(tbody);
      tableWrap.appendChild(table);
      bodyEl.appendChild(tableWrap);
    }

    details.appendChild(bodyEl);
    hostEl.appendChild(details);
  }

  function mountWorktreeHealthSection(hostEl, opts) {
    if (!hostEl || !_HAS_DOCUMENT) return;
    const options = opts && typeof opts === "object" ? opts : {};
    const activeRepo = getActiveRepoId();
    if (RUNTIME.worktrees_api && !options.skipFetch && state.worktreesRepo !== activeRepo && !state.worktreesLoading && !state.worktreesError) {
      fetchWorktreesData(false);
    }
    renderWorktreeHealthDom(hostEl, state.worktreesData, {
      defaultOpen: Boolean(options.defaultOpen),
      loading: state.worktreesLoading,
      error: state.worktreesError,
      gcResult: state.worktreesGcResult,
      gcConfirmOpen: state.worktreesGcConfirmOpen,
      onRefresh: () => fetchWorktreesData(true),
      onDryRunGc: () => runWorktreesGc(false),
      onRequestConfirmGc: () => {
        state.worktreesGcConfirmOpen = true;
        mountWorktreeHealthSection(hostEl, { ...options, skipFetch: true });
      },
      onCancelConfirmGc: () => {
        state.worktreesGcConfirmOpen = false;
        mountWorktreeHealthSection(hostEl, { ...options, skipFetch: true });
      },
      onConfirmGc: () => runWorktreesGc(true),
    });
  }

  function formatAttemptCategoryLabel(cat) {
    const c = String(cat || "manual_rewind").toLowerCase();
    if (c === "verify_fail") return t("rewind.cat_verify_fail");
    if (c === "retry_loop") return t("rewind.cat_retry_loop");
    if (c === "stalled_dirty") return t("rewind.cat_stalled_dirty");
    return t("rewind.cat_manual_rewind");
  }

  function renderCardAttemptsDom(hostEl, data, it, opts) {
    if (!hostEl || !_HAS_DOCUMENT) return;
    const options = opts && typeof opts === "object" ? opts : {};
    while (hostEl.firstChild) hostEl.removeChild(hostEl.firstChild);

    if (options.liveRequired) {
      hostEl.appendChild(_makeSafeEl("div", "dirty-diff-banner is-warn", t("rewind.live_required")));
      return;
    }
    if (!data || data.ok === false) {
      hostEl.appendChild(_makeSafeEl("div", "dirty-diff-banner is-danger", t("rewind.load_failed")));
      return;
    }

    const attempts = Array.isArray(data.attempts) ? data.attempts : [];
    if (typeof options.onRefresh === "function") {
      const topRow = _makeSafeEl("div", "dirty-diff-meta-bar");
      topRow.appendChild(_makeSafeEl("span", "pill pill-mono", `${attempts.length}`));
      const refBtn = _makeSafeEl("button", "btn btn-sm", t("common.refresh"));
      refBtn.type = "button";
      refBtn.addEventListener("click", () => options.onRefresh());
      topRow.appendChild(refBtn);
      hostEl.appendChild(topRow);
    }

    if (!attempts.length) {
      hostEl.appendChild(_makeSafeEl("div", "dirty-diff-banner is-ok", t("rewind.no_attempts")));
      return;
    }

    attempts.forEach((att) => {
      const card = _makeSafeEl("div", "attempt-card");
      const head = _makeSafeEl("div", "attempt-card-head");
      const left = _makeSafeEl("div", "wt-summary-chips");
      left.appendChild(_makeSafeEl("span", "pill pill-mono", t("rewind.epoch_badge", { epoch: Number(att.claim_epoch || 0) })));
      left.appendChild(_makeSafeEl("span", "pill pill-held", formatAttemptCategoryLabel(att.failure_category)));
      if (att.retry_loop_detected) {
        left.appendChild(_makeSafeEl("span", "pill pill-danger", t("rewind.retry_loop_badge")));
      }
      if (att.branch) {
        const br = _makeSafeEl("code", "wt-branch-code", String(att.branch));
        br.setAttribute("dir", "ltr");
        left.appendChild(br);
      }
      head.appendChild(left);
      if (att.ts) {
        head.appendChild(_makeSafeEl("span", "", String(att.ts)));
      }
      card.appendChild(head);

      const dsLine = att.diffstat && att.diffstat.one_line ? String(att.diffstat.one_line) : "";
      if (dsLine) {
        const dsCode = _makeSafeEl("code", "wt-sha-code", dsLine);
        dsCode.setAttribute("dir", "ltr");
        card.appendChild(dsCode);
      }

      const lesson = String(att.reason || att.negative_memory || "").trim();
      if (lesson) {
        const lessonEl = _makeSafeEl("div", "attempt-lesson");
        lessonEl.appendChild(_makeSafeEl("strong", "", `${t("rewind.lesson_label")} `));
        lessonEl.appendChild(document.createTextNode(lesson));
        card.appendChild(lessonEl);
      }

      const files = Array.isArray(att.files_touched) ? att.files_touched : [];
      if (files.length) {
        const filesRow = _makeSafeEl("div", "attempt-files-list");
        files.forEach((f) => {
          const chip = _makeSafeEl("span", "attempt-file-chip", String(f));
          chip.setAttribute("dir", "ltr");
          filesRow.appendChild(chip);
        });
        card.appendChild(filesRow);
      }

      hostEl.appendChild(card);
    });
  }

  function openRewindCardModal(it, onSuccess) {
    if (!_HAS_DOCUMENT || !it) return;
    let dlg = document.getElementById("rewindCardDialog");
    if (!dlg) {
      dlg = _makeSafeEl("dialog", "inspector-dialog rewind-dialog");
      dlg.id = "rewindCardDialog";
      dlg.setAttribute("closedby", "any");
      dlg.setAttribute("aria-labelledby", "rewindDialogTitle");
      document.body.appendChild(dlg);
      if (typeof dlg.showModal !== "function") {
        dlg.addEventListener("click", (ev) => {
          if (ev.target === dlg) dlg.removeAttribute("open");
        });
      }
    }
    while (dlg.firstChild) dlg.removeChild(dlg.firstChild);

    const hdr = _makeSafeEl("div", "inspector-header");
    const hdrLeft = document.createElement("div");
    const titleEl = _makeSafeEl("h1", "inspector-title", t("rewind.modal_title", { card: it.id || it.uid || "" }));
    titleEl.id = "rewindDialogTitle";
    hdrLeft.appendChild(titleEl);
    hdr.appendChild(hdrLeft);
    const closeBtn = _makeSafeEl("button", "btn btn-sm", t("common.close"));
    closeBtn.type = "button";
    closeBtn.addEventListener("click", () => {
      if (typeof dlg.close === "function") dlg.close();
      else dlg.removeAttribute("open");
    });
    hdr.appendChild(closeBtn);
    dlg.appendChild(hdr);

    const body = _makeSafeEl("div", "inspector-body");
    body.appendChild(_makeSafeEl("div", "dirty-diff-banner is-warn", t("rewind.modal_warning")));

    const form = _makeSafeEl("form", "rewind-form");
    const reasonField = _makeSafeEl("label", "rewind-field");
    reasonField.appendChild(_makeSafeEl("span", "", t("rewind.reason_label")));
    const reasonInput = document.createElement("textarea");
    reasonInput.name = "reason";
    reasonInput.rows = 3;
    reasonInput.required = true;
    reasonInput.placeholder = t("rewind.reason_placeholder");
    reasonField.appendChild(reasonInput);
    form.appendChild(reasonField);

    const catField = _makeSafeEl("label", "rewind-field");
    catField.appendChild(_makeSafeEl("span", "", t("rewind.category_label")));
    const catSel = document.createElement("select");
    catSel.name = "failure_category";
    [
      ["manual_rewind", t("rewind.cat_manual_rewind")],
      ["verify_fail", t("rewind.cat_verify_fail")],
      ["retry_loop", t("rewind.cat_retry_loop")],
      ["stalled_dirty", t("rewind.cat_stalled_dirty")],
    ].forEach(([val, lbl]) => {
      const opt = document.createElement("option");
      opt.value = val;
      opt.textContent = lbl;
      catSel.appendChild(opt);
    });
    catField.appendChild(catSel);
    form.appendChild(catField);

    const keepLabel = _makeSafeEl("label", "rewind-keep-toggle");
    const keepChk = document.createElement("input");
    keepChk.type = "checkbox";
    keepChk.name = "keep_worktree";
    keepLabel.appendChild(keepChk);
    keepLabel.appendChild(_makeSafeEl("span", "", t("rewind.keep_worktree_label")));
    form.appendChild(keepLabel);

    const actionsRow = _makeSafeEl("div", "replay-actions-bar");
    const submitBtn = _makeSafeEl("button", "btn btn-danger", t("rewind.confirm_btn"));
    submitBtn.type = "submit";
    const cancelBtn = _makeSafeEl("button", "btn", t("common.cancel"));
    cancelBtn.type = "button";
    cancelBtn.addEventListener("click", () => {
      if (typeof dlg.close === "function") dlg.close();
      else dlg.removeAttribute("open");
    });
    actionsRow.appendChild(submitBtn);
    actionsRow.appendChild(cancelBtn);
    form.appendChild(actionsRow);

    form.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      if (!RUNTIME.card_rewind_api) return;
      submitBtn.disabled = true;
      try {
        const { res, data } = await apiPostJson(RUNTIME.card_rewind_api, {
          epic: it.epic_id,
          card_id: it.id,
          reason: String(reasonInput.value || "").trim() || "manual rewind",
          failure_category: String(catSel.value || "manual_rewind"),
          keep_worktree: Boolean(keepChk.checked),
          expected_claim_epoch: it.claim_epoch != null ? it.claim_epoch : null,
        });
        if (!res.ok || !data || data.ok === false) {
          showToast((data && data.message) || t("rewind.failed_toast"), "error");
          submitBtn.disabled = false;
          return;
        }
        if (typeof dlg.close === "function") dlg.close();
        else dlg.removeAttribute("open");
        showToast(t("rewind.success_toast", { card: it.id, epoch: Number(data.new_epoch || 0) }), "ok");
        await _applyControlResponse(data, it.epic_id);
        if (typeof onSuccess === "function") await onSuccess(data);
      } catch (_err) {
        showToast(t("rewind.failed_toast"), "error");
        submitBtn.disabled = false;
      }
    });

    body.appendChild(form);
    dlg.appendChild(body);
    if (typeof dlg.showModal === "function") {
      if (!dlg.open) dlg.showModal();
    } else {
      dlg.setAttribute("open", "");
    }
  }

  function formatFinopsUsd(val) {
    if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
    const num = Number(val);
    return num >= 1 ? `$${num.toFixed(2)}` : `$${num.toFixed(4)}`;
  }

  function formatFinopsRate(val) {
    if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
    return `${Math.round(Number(val) * 100)}%`;
  }

  function formatFinopsDuration(secs) {
    if (secs === null || secs === undefined || Number.isNaN(Number(secs))) return "—";
    const s = Math.max(0, Number(secs));
    if (s < 60) return `${Math.round(s)}s`;
    if (s < 3600) return `${(s / 60).toFixed(1)}m`;
    return `${(s / 3600).toFixed(1)}h`;
  }

  function formatFinopsSourceBadge(source) {
    const src = String(source || "unattributed").toLowerCase();
    if (src === "explicit") return { label: t("finops.source_explicit"), cls: "pill-ready" };
    if (src === "user_pricing_table") return { label: t("finops.source_user_table"), cls: "pill-live" };
    if (src === "estimated_fallback") return { label: t("finops.source_fallback"), cls: "pill-held" };
    return { label: t("finops.source_unattributed"), cls: "pill-mono" };
  }

  async function fetchFinopsLeaderboard(force) {
    if (!RUNTIME.finops_leaderboard_api) return null;
    const activeRepo = getActiveRepoId();
    const epicFilter = state.finopsEpicFilter && state.finopsEpicFilter !== "all" ? state.finopsEpicFilter : "";
    const cacheKey = `${activeRepo}|${epicFilter}`;
    if (!force && state.finopsData && state.finopsRepo === cacheKey) {
      return state.finopsData;
    }
    if (state.finopsLoading) return null;
    state.finopsLoading = true;
    state.finopsError = "";
    try {
      const sep = RUNTIME.finops_leaderboard_api.includes("?") ? "&" : "?";
      const url = epicFilter
        ? `${RUNTIME.finops_leaderboard_api}${sep}epic=${encodeURIComponent(epicFilter)}`
        : RUNTIME.finops_leaderboard_api;
      const res = await fetch(url, { cache: "no-store" });
      const data = await res.json();
      if (!res.ok || !data || data.ok === false) {
        state.finopsError = (data && data.message) || t("finops.load_failed");
        return null;
      }
      state.finopsData = data;
      state.finopsRepo = cacheKey;
      return data;
    } catch (_err) {
      state.finopsError = t("finops.load_failed");
      return null;
    } finally {
      state.finopsLoading = false;
      if (state.tab === "finops") renderFinops({ skipFetch: true });
    }
  }

  async function copyFinopsShareCard() {
    if (!RUNTIME.finops_leaderboard_api) return;
    try {
      const sep = RUNTIME.finops_leaderboard_api.includes("?") ? "&" : "?";
      const epicFilter = state.finopsEpicFilter && state.finopsEpicFilter !== "all" ? state.finopsEpicFilter : "";
      let url = `${RUNTIME.finops_leaderboard_api}${sep}share_card=1&anonymize=1`;
      if (epicFilter) url += `&epic=${encodeURIComponent(epicFilter)}`;
      const res = await fetch(url, { cache: "no-store" });
      const data = await res.json();
      const md = res.ok && data && typeof data.share_card_markdown === "string" ? data.share_card_markdown : "";
      if (!md) {
        showToast(t("finops.share_failed"), "error");
        return;
      }
      state.finopsShareCardMarkdown = md;
      if (_HAS_DOCUMENT && navigator && navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
        try {
          await navigator.clipboard.writeText(md);
        } catch (_e) {}
      }
      showToast(t("finops.share_copied"), "ok");
      if (state.tab === "finops") renderFinops({ skipFetch: true });
    } catch (_err) {
      showToast(t("finops.share_failed"), "error");
    }
  }

  function renderFinopsLeaderboardDom(hostEl, data, opts) {
    if (!hostEl || !_HAS_DOCUMENT) return;
    const options = opts && typeof opts === "object" ? opts : {};
    while (hostEl.firstChild) hostEl.removeChild(hostEl.firstChild);

    const headerPanel = _makeSafeEl("div", "panel finops-header-card");
    const titleEl = _makeSafeEl("h2", "section-heading");
    titleEl.appendChild(_makeSafeEl("span", "", `📊 ${t("finops.title")}`));
    headerPanel.appendChild(titleEl);
    const subEl = _makeSafeEl("p", "replay-modal-desc", t("finops.subtitle"));
    headerPanel.appendChild(subEl);

    if (!RUNTIME.finops_leaderboard_api && !data) {
      headerPanel.appendChild(_makeSafeEl("div", "dirty-diff-banner is-warn", t("finops.live_required")));
      const cliBox = _makeSafeEl("pre", "finops-cli-snippet", "python3 eos/epic.py usage leaderboard --share-card");
      cliBox.setAttribute("dir", "ltr");
      headerPanel.appendChild(cliBox);
      hostEl.appendChild(headerPanel);
      return;
    }

    const toolbar = _makeSafeEl("div", "finops-toolbar");
    const leftGroup = _makeSafeEl("div", "toolbar-group");
    const epicSel = document.createElement("select");
    epicSel.id = "finopsEpicSelect";
    epicSel.setAttribute("aria-label", t("finops.filter_epic_aria"));
    const allOpt = document.createElement("option");
    allOpt.value = "all";
    allOpt.textContent = t("finops.all_epics");
    epicSel.appendChild(allOpt);
    const epicsList = Array.isArray(SNAP && SNAP.epics) ? SNAP.epics : [];
    epicsList.forEach((ep) => {
      if (!ep || !ep.id) return;
      const opt = document.createElement("option");
      opt.value = String(ep.id);
      opt.textContent = ep.title ? `${ep.id} — ${ep.title}` : String(ep.id);
      epicSel.appendChild(opt);
    });
    epicSel.value = options.epicFilter || "all";
    epicSel.addEventListener("change", () => {
      if (typeof options.onEpicChange === "function") options.onEpicChange(epicSel.value);
    });
    leftGroup.appendChild(epicSel);
    toolbar.appendChild(leftGroup);

    const rightGroup = _makeSafeEl("div", "toolbar-group");
    if (typeof options.onRefresh === "function") {
      const refBtn = _makeSafeEl("button", "btn btn-sm", `↻ ${t("common.refresh")}`);
      refBtn.type = "button";
      refBtn.addEventListener("click", () => options.onRefresh());
      rightGroup.appendChild(refBtn);
    }
    if (RUNTIME.finops_leaderboard_api && typeof options.onCopyShare === "function") {
      const shareBtn = _makeSafeEl("button", "btn btn-sm btn-primary", t("finops.copy_share_btn"));
      shareBtn.type = "button";
      shareBtn.id = "finopsCopyShareCardBtn";
      shareBtn.addEventListener("click", () => options.onCopyShare());
      rightGroup.appendChild(shareBtn);
    }
    toolbar.appendChild(rightGroup);
    headerPanel.appendChild(toolbar);
    hostEl.appendChild(headerPanel);

    if (options.loading && !data) {
      hostEl.appendChild(_makeSafeEl("div", "panel replay-preview-loading", t("finops.loading")));
      return;
    }
    if (options.error && !data) {
      hostEl.appendChild(_makeSafeEl("div", "dirty-diff-banner is-danger", String(options.error)));
      return;
    }

    const lb = data || {};
    const pStatus = lb.pricing_status || {};
    if (pStatus.uses_fallback || pStatus.is_stale) {
      const adv = _makeSafeEl("div", "finops-advisory-banner");
      if (pStatus.uses_fallback) {
        adv.appendChild(
          _makeSafeEl(
            "div",
            "",
            t("finops.pricing_advisory_fallback", { date: String(pStatus.effective_date || "2026-12-08") })
          )
        );
      }
      if (pStatus.is_stale) {
        adv.appendChild(
          _makeSafeEl(
            "div",
            "",
            t("finops.pricing_advisory_stale", {
              days: Number(pStatus.stale_after_days || 90),
              date: String(pStatus.effective_date || ""),
            })
          )
        );
      }
      hostEl.appendChild(adv);
    }

    const sum = lb.summary || {};
    const kpiGrid = _makeSafeEl("div", "finops-kpi-grid");
    [
      { label: t("finops.kpi_verified_cards"), val: String(Number(sum.total_verified_cards || 0)) },
      { label: t("finops.kpi_verified_cost"), val: formatFinopsUsd(sum.verified_cost_usd || 0) },
      { label: t("finops.kpi_rework_cost"), val: formatFinopsUsd(sum.rework_cost_usd || 0) },
      { label: t("finops.kpi_unattributed_cost"), val: formatFinopsUsd(sum.unattributed_cost_usd || 0) },
      { label: t("finops.kpi_first_pass"), val: formatFinopsRate(sum.first_pass_verify_rate) },
      { label: t("finops.kpi_retry_loop"), val: formatFinopsRate(sum.retry_loop_rate) },
      { label: t("finops.kpi_median_cycle"), val: formatFinopsDuration(sum.median_cycle_seconds) },
    ].forEach((k) => {
      const card = _makeSafeEl("div", "kpi-card");
      card.appendChild(_makeSafeEl("div", "kpi-label", k.label));
      card.appendChild(_makeSafeEl("div", "kpi-value", k.val));
      kpiGrid.appendChild(card);
    });
    hostEl.appendChild(kpiGrid);

    const rows = Array.isArray(lb.rows) ? lb.rows : [];
    const mainPanel = _makeSafeEl("div", "panel");
    if (!rows.length) {
      const emptyBox = _makeSafeEl("div", "finops-empty-card");
      emptyBox.appendChild(_makeSafeEl("h3", "section-heading", t("finops.empty_title")));
      emptyBox.appendChild(_makeSafeEl("p", "replay-modal-desc", t("finops.empty_body")));
      const cliEx = _makeSafeEl(
        "pre",
        "finops-cli-snippet",
        "python3 eos/epic.py usage record --tool claude --model claude-sonnet-4-5 --tokens 12000 --cost-usd 0.08 --card EPIC_001/S1-01\npython3 eos/epic.py usage ingest --tool all"
      );
      cliEx.setAttribute("dir", "ltr");
      emptyBox.appendChild(cliEx);
      mainPanel.appendChild(emptyBox);
    } else {
      const wrap = _makeSafeEl("div", "finops-table-wrap");
      const table = _makeSafeEl("table", "data-table");
      const thead = document.createElement("thead");
      const htr = document.createElement("tr");
      [
        t("finops.col_model_tool"),
        t("finops.col_verified_cards"),
        t("finops.col_cost_per_card"),
        t("finops.col_cost_breakdown"),
        t("finops.col_first_pass"),
        t("finops.col_retry_loop"),
        t("finops.col_median_cycle"),
        t("finops.col_source"),
      ].forEach((lbl) => htr.appendChild(_makeSafeEl("th", "", lbl)));
      thead.appendChild(htr);
      table.appendChild(thead);

      const tbody = document.createElement("tbody");
      rows.forEach((r) => {
        const tr = document.createElement("tr");

        const tdModel = document.createElement("td");
        const modelCell = _makeSafeEl("div", "finops-model-cell");
        const modelName = _makeSafeEl("span", "finops-model-name", `${String(r.tool || "")} / ${String(r.model || "")}`);
        modelName.setAttribute("dir", "ltr");
        modelCell.appendChild(modelName);
        if (r.model_family) {
          modelCell.appendChild(_makeSafeEl("span", "list-row-meta", String(r.model_family)));
        }
        tdModel.appendChild(modelCell);
        tr.appendChild(tdModel);

        const tdVer = document.createElement("td");
        tdVer.appendChild(document.createTextNode(String(Number(r.verified_cards || 0))));
        if (r.sample_size_warning) {
          tdVer.appendChild(document.createTextNode(" "));
          tdVer.appendChild(_makeSafeEl("span", "pill pill-held", t("finops.low_sample_badge", { count: Number(r.verified_cards || 0) })));
        }
        tr.appendChild(tdVer);

        const tdCpvc = document.createElement("td");
        tdCpvc.appendChild(_makeSafeEl("strong", "", formatFinopsUsd(r.cost_per_verified_card_usd)));
        tr.appendChild(tdCpvc);

        const tdBreak = document.createElement("td");
        tdBreak.textContent = `${formatFinopsUsd(r.verified_cost_usd)} / ${formatFinopsUsd(r.rework_cost_usd)} / ${formatFinopsUsd(r.unattributed_cost_usd)}`;
        tr.appendChild(tdBreak);

        tr.appendChild(_makeSafeEl("td", "", formatFinopsRate(r.first_pass_verify_rate)));
        tr.appendChild(_makeSafeEl("td", "", formatFinopsRate(r.retry_loop_rate)));
        tr.appendChild(_makeSafeEl("td", "", formatFinopsDuration(r.median_cycle_seconds)));

        const tdSrc = document.createElement("td");
        const primarySrc = (r.cost_source_summary && r.cost_source_summary.primary) || "unattributed";
        const srcInfo = formatFinopsSourceBadge(primarySrc);
        tdSrc.appendChild(_makeSafeEl("span", `pill ${srcInfo.cls}`, srcInfo.label));
        tr.appendChild(tdSrc);

        tbody.appendChild(tr);
      });
      table.appendChild(tbody);
      wrap.appendChild(table);
      mainPanel.appendChild(wrap);
    }
    hostEl.appendChild(mainPanel);

    const stages = Array.isArray(lb.by_stage) ? lb.by_stage : [];
    if (stages.length) {
      const stagePanel = _makeSafeEl("div", "panel");
      stagePanel.style.marginBlockStart = "16px";
      stagePanel.appendChild(_makeSafeEl("h3", "section-heading", t("finops.stage_heading")));
      const sWrap = _makeSafeEl("div", "finops-table-wrap");
      const sTable = _makeSafeEl("table", "data-table");
      const sHead = document.createElement("thead");
      const sHtr = document.createElement("tr");
      [
        t("finops.col_stage"),
        t("finops.col_verified_cards"),
        t("finops.kpi_verified_cost"),
        t("finops.kpi_rework_cost"),
        t("finops.col_first_pass"),
        t("finops.col_median_cycle"),
      ].forEach((lbl) => sHtr.appendChild(_makeSafeEl("th", "", lbl)));
      sHead.appendChild(sHtr);
      sTable.appendChild(sHead);
      const sBody = document.createElement("tbody");
      stages.forEach((st) => {
        const str = document.createElement("tr");
        str.appendChild(_makeSafeEl("td", "", String(st.stage || "")));
        str.appendChild(_makeSafeEl("td", "", String(Number(st.verified_cards || 0))));
        str.appendChild(_makeSafeEl("td", "", formatFinopsUsd(st.verified_cost_usd || 0)));
        str.appendChild(_makeSafeEl("td", "", formatFinopsUsd(st.rework_cost_usd || 0)));
        str.appendChild(_makeSafeEl("td", "", formatFinopsRate(st.first_pass_verify_rate)));
        str.appendChild(_makeSafeEl("td", "", formatFinopsDuration(st.median_cycle_seconds)));
        sBody.appendChild(str);
      });
      sTable.appendChild(sBody);
      sWrap.appendChild(sTable);
      stagePanel.appendChild(sWrap);
      hostEl.appendChild(stagePanel);
    }

    if (options.shareCardMarkdown) {
      const sharePanel = _makeSafeEl("div", "panel");
      sharePanel.style.marginBlockStart = "16px";
      sharePanel.appendChild(_makeSafeEl("h3", "section-heading", t("finops.share_preview_title")));
      const pre = _makeSafeEl("pre", "finops-share-preview", String(options.shareCardMarkdown));
      pre.setAttribute("dir", "ltr");
      sharePanel.appendChild(pre);
      hostEl.appendChild(sharePanel);
    }
  }

  function renderFinops(opts) {
    const el = _HAS_DOCUMENT ? document.getElementById("panel-finops") : null;
    if (!el) return;
    const options = opts && typeof opts === "object" ? opts : {};
    const activeRepo = getActiveRepoId();
    const epicFilter = state.finopsEpicFilter && state.finopsEpicFilter !== "all" ? state.finopsEpicFilter : "";
    const cacheKey = `${activeRepo}|${epicFilter}`;
    if (RUNTIME.finops_leaderboard_api && !options.skipFetch && state.finopsRepo !== cacheKey && !state.finopsLoading && !state.finopsError) {
      fetchFinopsLeaderboard(false);
    }
    renderFinopsLeaderboardDom(el, state.finopsData, {
      loading: state.finopsLoading,
      error: state.finopsError,
      epicFilter: state.finopsEpicFilter || "all",
      shareCardMarkdown: state.finopsShareCardMarkdown,
      onEpicChange: (nextEpic) => {
        state.finopsEpicFilter = nextEpic || "all";
        state.finopsRepo = null;
        fetchFinopsLeaderboard(true);
      },
      onRefresh: () => fetchFinopsLeaderboard(true),
      onCopyShare: () => copyFinopsShareCard(),
    });
    const bakeoffHost = document.createElement("section");
    bakeoffHost.id = "finopsBakeoffsHost";
    bakeoffHost.style.marginBlockStart = "16px";
    el.appendChild(bakeoffHost);
    mountBakeoffsSection(bakeoffHost);
  }

  // --- v1.6.0: Recall 5-Group Drawer, wake_on: Triggers, Bake-Off Preview & #epic Factory Room ---
  function sanitizeSvgDataUri(rawSvg) {
    const cleaned = String(rawSvg || "")
      .replace(/<\s*script\b[^>]*>[\s\S]*?<\s*\/\s*script\s*>/gi, "")
      .replace(/\bon[a-z]+\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+)/gi, "")
      .trim();
    if (!cleaned || !cleaned.includes("<svg")) return "";
    return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(cleaned)}`;
  }

  function getCardWakeTriggerInfo(it) {
    if (!it || it.item_kind !== "card") return null;
    const eid = String(it.epic_id || "").trim();
    const cid = String(it.id || "").trim();
    const liveData = state.wakeTriggersData;
    if (liveData && typeof liveData === "object") {
      const woken = Array.isArray(liveData.woken_candidates) ? liveData.woken_candidates : [];
      const waiting = Array.isArray(liveData.waiting_triggers) ? liveData.waiting_triggers : [];
      const hitWoken = woken.find((w) => w && w.epic_id === eid && w.card_id === cid);
      if (hitWoken) return hitWoken;
      const hitWait = waiting.find((w) => w && w.epic_id === eid && w.card_id === cid);
      if (hitWait) return hitWait;
    }
    const wo = it.wake_on;
    if (wo && typeof wo === "object" && Object.keys(wo).length > 0) {
      const snoozedUntil = wo.snoozed_until ? String(wo.snoozed_until) : "";
      const summaryBits = Object.keys(wo)
        .filter((k) => k !== "mode")
        .map((k) => `${k}: ${String(wo[k])}`);
      return {
        epic_id: eid,
        card_id: cid,
        decision: snoozedUntil ? "snoozed_defer" : "waiting_condition_unmet",
        is_snoozed: Boolean(snoozedUntil),
        snoozed_until: snoozedUntil || null,
        summary: summaryBits.join(", "),
      };
    }
    return null;
  }

  function renderCardWakeChipHtml(it) {
    const info = getCardWakeTriggerInfo(it);
    if (!info) return "";
    const isReady = info.decision === "surface_ready_to_wake";
    const cls = isReady ? "wake-chip-ready" : "wake-chip-waiting";
    const label = isReady
      ? t("wake.trigger_chip_ready")
      : info.is_snoozed && info.snoozed_until
      ? t("wake.snoozed_badge", { date: info.snoozed_until })
      : t("wake.trigger_chip_waiting");
    const titleTxt = info.summary || label;
    return `<span class="pill ${cls}" title="${esc(titleTxt)}">${esc(label)}</span>`;
  }

  async function fetchWakeTriggers(force) {
    if (!RUNTIME.wake_triggers_api) return null;
    const activeRepo = getActiveRepoId();
    if (!force && state.wakeTriggersData && state.wakeTriggersRepo === activeRepo) {
      return state.wakeTriggersData;
    }
    if (state.wakeTriggersLoading) return null;
    state.wakeTriggersLoading = true;
    state.wakeTriggersError = "";
    try {
      const res = await fetch(RUNTIME.wake_triggers_api, { cache: "no-store" });
      const data = await res.json();
      if (!res.ok || !data || data.ok === false) {
        state.wakeTriggersError = (data && data.message) || t("wake.load_failed");
        return null;
      }
      state.wakeTriggersData = data;
      state.wakeTriggersRepo = activeRepo;
      return data;
    } catch (_err) {
      state.wakeTriggersError = t("wake.load_failed");
      return null;
    } finally {
      state.wakeTriggersLoading = false;
      if (state.tab === "overview") {
        const ovHost = _HAS_DOCUMENT ? document.getElementById("overviewWakeTriggersHost") : null;
        if (ovHost) mountWakeTriggersSection(ovHost, { compact: true, skipFetch: true });
      } else if (state.tab === "audit") {
        const auHost = _HAS_DOCUMENT ? document.getElementById("auditWakeTriggersHost") : null;
        if (auHost) mountWakeTriggersSection(auHost, { compact: false, skipFetch: true });
      }
    }
  }

  async function wakeCardRequest(epicId, cardId) {
    if (!RUNTIME.writable || !RUNTIME.card_wake_api) {
      showToast(t("wake.readonly_hint"), "warn");
      return null;
    }
    try {
      const { res, data } = await apiPostJson(RUNTIME.card_wake_api, {
        epic_id: epicId,
        card_id: cardId,
        by: getLocalHandle(),
      });
      if (!res.ok || !data || data.ok === false) {
        showToast((data && data.message) || t("wake.action_failed"), "error");
        return null;
      }
      await _applyControlResponse(data, epicId);
      await fetchWakeTriggers(true);
      showToast(t("wake.woken_toast", { card: `${epicId}/${cardId}` }), "ok");
      return data;
    } catch (_err) {
      showToast(t("wake.action_failed"), "error");
      return null;
    }
  }

  async function snoozeCardRequest(epicId, cardId, opts) {
    if (!RUNTIME.writable || !RUNTIME.card_snooze_api) {
      showToast(t("wake.readonly_hint"), "warn");
      return null;
    }
    const o = opts && typeof opts === "object" ? opts : {};
    const clearFlag = Boolean(o.clear);
    const daysVal = Number.isInteger(o.days) ? o.days : 7;
    try {
      const { res, data } = await apiPostJson(RUNTIME.card_snooze_api, {
        epic_id: epicId,
        card_id: cardId,
        days: daysVal,
        clear: clearFlag,
        by: getLocalHandle(),
      });
      if (!res.ok || !data || data.ok === false) {
        showToast((data && data.message) || t("wake.action_failed"), "error");
        return null;
      }
      await _applyControlResponse(data, epicId);
      await fetchWakeTriggers(true);
      showToast(
        clearFlag
          ? t("wake.cleared_toast", { card: `${epicId}/${cardId}` })
          : t("wake.snoozed_toast", { card: `${epicId}/${cardId}` }),
        "ok"
      );
      return data;
    } catch (_err) {
      showToast(t("wake.action_failed"), "error");
      return null;
    }
  }

  function renderWakeTriggersDom(hostEl, data, opts) {
    if (!hostEl || !_HAS_DOCUMENT) return;
    const options = opts && typeof opts === "object" ? opts : {};
    while (hostEl.firstChild) hostEl.removeChild(hostEl.firstChild);

    const woken = data && Array.isArray(data.woken_candidates) ? data.woken_candidates : [];
    const waiting = data && Array.isArray(data.waiting_triggers) ? data.waiting_triggers : [];
    if (options.compact && !woken.length && !waiting.length) {
      return;
    }
    if (!RUNTIME.wake_triggers_api && !woken.length && !waiting.length) {
      return;
    }

    const panel = _makeSafeEl("div", "panel wake-triage-panel");
    panel.style.marginBlockEnd = "16px";
    const head = _makeSafeEl("h2", "section-heading");
    const leftTitle = _makeSafeEl("span", "", `⏳ ${t("wake.panel_title")}`);
    head.appendChild(leftTitle);

    const badges = _makeSafeEl("span", "toolbar-group");
    if (woken.length) {
      badges.appendChild(_makeSafeEl("span", "pill wake-chip-ready", t("wake.ready_count", { count: woken.length })));
    }
    badges.appendChild(_makeSafeEl("span", "pill wake-chip-waiting", t("wake.waiting_count", { count: waiting.length })));
    if (typeof options.onRefresh === "function" && RUNTIME.wake_triggers_api) {
      const refBtn = _makeSafeEl("button", "btn btn-sm", `↻ ${t("common.refresh")}`);
      refBtn.type = "button";
      refBtn.addEventListener("click", () => options.onRefresh());
      badges.appendChild(refBtn);
    }
    head.appendChild(badges);
    panel.appendChild(head);

    if (options.error && !data) {
      panel.appendChild(_makeSafeEl("div", "dirty-diff-banner is-danger", String(options.error)));
      hostEl.appendChild(panel);
      return;
    }

    const rows = [...woken.map((r) => ({ ...r, _ready: true })), ...waiting.map((r) => ({ ...r, _ready: false }))];
    if (!rows.length) {
      panel.appendChild(_makeSafeEl("div", "empty-state", t("wake.empty")));
      hostEl.appendChild(panel);
      return;
    }

    const stack = _makeSafeEl("div", "list-stack");
    rows.slice(0, options.compact ? 6 : 30).forEach((item) => {
      const row = _makeSafeEl("div", `wake-triage-row ${item._ready ? "is-ready" : "is-waiting"}`);
      const info = _makeSafeEl("div", "wake-triage-info");
      const titleLine = _makeSafeEl("div", "list-row-title");
      const uid = `${item.epic_id}/${item.card_id}`;
      const cardBtn = _makeSafeEl("button", "btn btn-sm", String(item.card_id || ""));
      cardBtn.type = "button";
      cardBtn.setAttribute("data-open-item", uid);
      titleLine.appendChild(cardBtn);
      titleLine.appendChild(document.createTextNode(" "));
      const stBadge = _makeSafeEl(
        "span",
        `pill ${item._ready ? "wake-chip-ready" : "wake-chip-waiting"}`,
        item._ready
          ? t("wake.ready_badge")
          : item.is_snoozed && item.snoozed_until
          ? t("wake.snoozed_badge", { date: item.snoozed_until })
          : t("wake.waiting_badge")
      );
      titleLine.appendChild(stBadge);
      titleLine.appendChild(document.createTextNode(` ${String(item.title || "")}`));
      info.appendChild(titleLine);

      const metaLine = _makeSafeEl(
        "div",
        "list-row-meta",
        `${String(item.epic_id || "")}${item.summary ? " · " + String(item.summary) : ""}`
      );
      info.appendChild(metaLine);
      row.appendChild(info);

      const actions = _makeSafeEl("div", "wake-triage-actions");
      const canWrite = Boolean(RUNTIME.writable && RUNTIME.card_wake_api && RUNTIME.card_snooze_api);
      const wakeBtn = _makeSafeEl("button", "btn btn-sm btn-ok", `⚡ ${t("wake.wake_to_todo_btn")}`);
      wakeBtn.type = "button";
      wakeBtn.setAttribute("data-wake-card", uid);
      if (!canWrite) {
        wakeBtn.disabled = true;
        wakeBtn.title = t("wake.readonly_hint");
      }
      actions.appendChild(wakeBtn);

      const snoozeBtn = _makeSafeEl("button", "btn btn-sm", `⏳ ${t("wake.snooze_7d_btn")}`);
      snoozeBtn.type = "button";
      snoozeBtn.setAttribute("data-snooze-card", uid);
      if (!canWrite) {
        snoozeBtn.disabled = true;
        snoozeBtn.title = t("wake.readonly_hint");
      }
      actions.appendChild(snoozeBtn);

      const clearBtn = _makeSafeEl("button", "btn btn-sm btn-quiet", t("wake.clear_trigger_btn"));
      clearBtn.type = "button";
      clearBtn.setAttribute("data-clear-wake", uid);
      if (!canWrite) {
        clearBtn.disabled = true;
        clearBtn.title = t("wake.readonly_hint");
      }
      actions.appendChild(clearBtn);

      row.appendChild(actions);
      stack.appendChild(row);
    });
    panel.appendChild(stack);
    hostEl.appendChild(panel);
  }

  function mountWakeTriggersSection(hostEl, opts) {
    if (!hostEl || !_HAS_DOCUMENT) return;
    const options = opts && typeof opts === "object" ? opts : {};
    const activeRepo = getActiveRepoId();
    if (RUNTIME.wake_triggers_api && !options.skipFetch && state.wakeTriggersRepo !== activeRepo && !state.wakeTriggersLoading && !state.wakeTriggersError) {
      fetchWakeTriggers(false);
    }
    renderWakeTriggersDom(hostEl, state.wakeTriggersData, {
      compact: Boolean(options.compact),
      error: state.wakeTriggersError,
      onRefresh: () => fetchWakeTriggers(true),
    });
  }

  async function toggleRecallDrawer(forceOpen) {
    state.recallOpen = typeof forceOpen === "boolean" ? forceOpen : !state.recallOpen;
    const drawer = _HAS_DOCUMENT ? document.getElementById("recallDrawer") : null;
    const toggleBtn = _HAS_DOCUMENT ? document.getElementById("recallToggleBtn") : null;
    if (drawer) drawer.hidden = !state.recallOpen;
    if (toggleBtn) toggleBtn.setAttribute("aria-expanded", String(Boolean(state.recallOpen)));
    if (state.recallOpen) {
      syncRecallEpicOptions();
      renderRecallDrawerDom();
      const inp = _HAS_DOCUMENT ? document.getElementById("recallSearchInput") : null;
      if (inp && typeof inp.focus === "function") inp.focus();
    }
  }

  function syncRecallEpicOptions() {
    if (!_HAS_DOCUMENT) return;
    const sel = document.getElementById("recallEpicSelect");
    if (!sel) return;
    while (sel.firstChild) sel.removeChild(sel.firstChild);
    const allOpt = document.createElement("option");
    allOpt.value = "all";
    allOpt.textContent = t("recall.all_epics");
    sel.appendChild(allOpt);
    (Array.isArray(SNAP && SNAP.epics) ? SNAP.epics : []).forEach((ep) => {
      if (!ep || !ep.id) return;
      const opt = document.createElement("option");
      opt.value = String(ep.id);
      opt.textContent = ep.title ? `${ep.id} — ${ep.title}` : String(ep.id);
      sel.appendChild(opt);
    });
    sel.value = state.recallEpic || "all";
  }

  async function fetchRecallResults(force) {
    if (!RUNTIME.recall_api) {
      renderRecallDrawerDom();
      return null;
    }
    const q = String(state.recallQuery || "").trim();
    const epicFilter = state.recallEpic && state.recallEpic !== "all" ? state.recallEpic : "";
    const noDecay = Boolean(state.recallNoDecay);
    const activeRepo = getActiveRepoId();
    const cacheKey = `${activeRepo}|${q}|${epicFilter}|${noDecay ? "1" : "0"}`;
    if (!force && state.recallData && state.recallRepo === cacheKey) {
      renderRecallDrawerDom();
      return state.recallData;
    }
    state.recallLoading = true;
    state.recallError = "";
    renderRecallDrawerDom();
    try {
      const sep = RUNTIME.recall_api.includes("?") ? "&" : "?";
      const params = new URLSearchParams();
      params.set("q", q);
      if (epicFilter) params.set("epic", epicFilter);
      if (noDecay) params.set("no_decay", "1");
      params.set("limit", "15");
      const url = `${RUNTIME.recall_api}${sep}${params.toString()}`;
      const res = await fetch(url, { cache: "no-store" });
      const data = await res.json();
      if (!res.ok || !data || data.ok === false) {
        state.recallError = (data && data.message) || t("recall.load_failed");
        return null;
      }
      state.recallData = data;
      state.recallRepo = cacheKey;
      return data;
    } catch (_err) {
      state.recallError = t("recall.load_failed");
      return null;
    } finally {
      state.recallLoading = false;
      renderRecallDrawerDom();
    }
  }

  function renderRecallDrawerDom() {
    if (!_HAS_DOCUMENT) return;
    const body = document.getElementById("recallBody");
    if (!body) return;
    while (body.firstChild) body.removeChild(body.firstChild);

    if (!RUNTIME.recall_api) {
      body.appendChild(_makeSafeEl("div", "dirty-diff-banner is-warn", t("recall.live_required")));
      return;
    }
    if (state.recallLoading) {
      body.appendChild(_makeSafeEl("div", "empty-state", t("recall.loading")));
      return;
    }
    if (state.recallError) {
      body.appendChild(_makeSafeEl("div", "dirty-diff-banner is-danger", String(state.recallError)));
      return;
    }
    const data = state.recallData;
    if (!data) {
      body.appendChild(_makeSafeEl("div", "empty-state", t("recall.prompt_hint")));
      return;
    }

    const anchors = Array.isArray(data.anchors) ? data.anchors : [];
    const bridges = Array.isArray(data.bridges) ? data.bridges : [];
    const groups = data.groups && typeof data.groups === "object" ? data.groups : {};

    const sumBar = _makeSafeEl("div", "recall-summary-bar");
    sumBar.appendChild(
      _makeSafeEl("span", "", t("recall.hits_summary", { hits: anchors.length, bridges: bridges.length }))
    );
    body.appendChild(sumBar);

    if (!anchors.length) {
      body.appendChild(_makeSafeEl("div", "empty-state", t("recall.empty_hits", { query: String(state.recallQuery || "") })));
    }

    const groupDefs = [
      { key: "shipped", label: t("recall.group_shipped"), pillCls: "pill-done" },
      { key: "active", label: t("recall.group_active"), pillCls: "pill-claimed" },
      { key: "waiting", label: t("recall.group_waiting"), pillCls: "pill-held" },
      { key: "standing_decisions", label: t("recall.group_standing_decisions"), pillCls: "pill-ready" },
      { key: "rejected_negative_memory", label: t("recall.group_rejected_negative_memory"), pillCls: "pill-danger" },
    ];
    groupDefs.forEach((g) => {
      const hits = Array.isArray(groups[g.key]) ? groups[g.key] : [];
      const card = _makeSafeEl("div", "recall-group-card");
      const gHead = _makeSafeEl("div", "recall-group-head");
      gHead.appendChild(_makeSafeEl("span", "", g.label));
      gHead.appendChild(_makeSafeEl("span", `pill ${g.pillCls}`, String(hits.length)));
      card.appendChild(gHead);
      hits.forEach((h) => {
        const row = _makeSafeEl("div", "recall-hit-row");
        const rHead = _makeSafeEl("div", "recall-hit-head");
        const leftMeta = _makeSafeEl("span", "k-card-meta");
        const cid = String(h.card_id || h.doc_id || "");
        const eid = String(h.epic_id || "");
        const matchedUid = findItemUidByCardRef(eid, cid);
        if (matchedUid) {
          const openBtn = _makeSafeEl("button", "btn btn-sm", cid);
          openBtn.type = "button";
          openBtn.setAttribute("data-open-item", matchedUid);
          leftMeta.appendChild(openBtn);
        } else {
          leftMeta.appendChild(_makeSafeEl("span", "pill pill-mono", cid));
        }
        if (eid) leftMeta.appendChild(_makeSafeEl("span", "pill pill-mono", eid));
        if (h.status) leftMeta.appendChild(_makeSafeEl("span", "pill", String(h.status)));
        rHead.appendChild(leftMeta);
        if (typeof h.score === "number") {
          rHead.appendChild(_makeSafeEl("span", "pill", h.score.toFixed(3)));
        }
        row.appendChild(rHead);
        row.appendChild(_makeSafeEl("div", "recall-hit-title", String(h.title || cid)));
        if (h.snippet && h.snippet !== h.title) {
          row.appendChild(_makeSafeEl("div", "recall-hit-snippet", String(h.snippet)));
        }
        card.appendChild(row);
      });
      body.appendChild(card);
    });

    const bridgesPanel = _makeSafeEl("div", "recall-bridges-panel");
    const bHead = _makeSafeEl("div", "recall-group-head");
    bHead.appendChild(_makeSafeEl("span", "", t("recall.bridges_heading")));
    bHead.appendChild(_makeSafeEl("span", "pill", String(bridges.length)));
    bridgesPanel.appendChild(bHead);
    if (!bridges.length) {
      bridgesPanel.appendChild(_makeSafeEl("div", "recall-hit-snippet", t("recall.no_bridges")));
    } else {
      bridges.forEach((br) => {
        const line = _makeSafeEl("div", "recall-bridge-line", String((br && br.path_text) || ""));
        line.setAttribute("dir", "ltr");
        bridgesPanel.appendChild(line);
      });
    }
    body.appendChild(bridgesPanel);
  }

  async function fetchBakeoffs(force) {
    if (!RUNTIME.bakeoffs_api) return null;
    const activeRepo = getActiveRepoId();
    if (!force && state.bakeoffsData && state.bakeoffsRepo === activeRepo) {
      return state.bakeoffsData;
    }
    if (state.bakeoffsLoading) return null;
    state.bakeoffsLoading = true;
    state.bakeoffsError = "";
    try {
      const res = await fetch(RUNTIME.bakeoffs_api, { cache: "no-store" });
      const data = await res.json();
      if (!res.ok || !data || data.ok === false) {
        state.bakeoffsError = (data && data.message) || t("bakeoff.load_failed");
        return null;
      }
      state.bakeoffsData = data;
      state.bakeoffsRepo = activeRepo;
      return data;
    } catch (_err) {
      state.bakeoffsError = t("bakeoff.load_failed");
      return null;
    } finally {
      state.bakeoffsLoading = false;
      if (state.tab === "finops") {
        const host = _HAS_DOCUMENT ? document.getElementById("finopsBakeoffsHost") : null;
        if (host) mountBakeoffsSection(host, { skipFetch: true });
      }
    }
  }

  function renderBakeoffsDom(hostEl, data, opts) {
    if (!hostEl || !_HAS_DOCUMENT) return;
    const options = opts && typeof opts === "object" ? opts : {};
    while (hostEl.firstChild) hostEl.removeChild(hostEl.firstChild);

    const panel = _makeSafeEl("div", "panel bakeoff-panel");
    const head = _makeSafeEl("h2", "section-heading");
    head.appendChild(_makeSafeEl("span", "", `🧪 ${t("bakeoff.panel_title")}`));
    const right = _makeSafeEl("span", "toolbar-group");
    const reports = data && Array.isArray(data.reports) ? data.reports : [];
    right.appendChild(_makeSafeEl("span", "pill", String(reports.length)));
    if (typeof options.onRefresh === "function" && RUNTIME.bakeoffs_api) {
      const refBtn = _makeSafeEl("button", "btn btn-sm", `↻ ${t("common.refresh")}`);
      refBtn.type = "button";
      refBtn.addEventListener("click", () => options.onRefresh());
      right.appendChild(refBtn);
    }
    head.appendChild(right);
    panel.appendChild(head);
    panel.appendChild(_makeSafeEl("p", "replay-modal-desc", t("bakeoff.subtitle")));

    if (!RUNTIME.bakeoffs_api && !data) {
      panel.appendChild(_makeSafeEl("div", "dirty-diff-banner is-warn", t("bakeoff.live_required")));
      hostEl.appendChild(panel);
      return;
    }
    if (options.loading && !data) {
      panel.appendChild(_makeSafeEl("div", "empty-state", t("bakeoff.loading")));
      hostEl.appendChild(panel);
      return;
    }
    if (options.error && !data) {
      panel.appendChild(_makeSafeEl("div", "dirty-diff-banner is-danger", String(options.error)));
      hostEl.appendChild(panel);
      return;
    }
    if (!reports.length) {
      panel.appendChild(_makeSafeEl("div", "empty-state", t("bakeoff.empty")));
      hostEl.appendChild(panel);
      return;
    }

    const selected = reports.find((r) => r && r.bakeoff_id === state.bakeoffSelectedId) || reports[0];
    if (selected && selected.bakeoff_id) state.bakeoffSelectedId = String(selected.bakeoff_id);

    const grid = _makeSafeEl("div", "bakeoff-grid");
    const list = _makeSafeEl("div", "bakeoff-run-list");
    reports.forEach((r) => {
      if (!r) return;
      const bid = String(r.bakeoff_id || "");
      const btn = _makeSafeEl("button", `bakeoff-run-btn${selected && selected.bakeoff_id === bid ? " is-selected" : ""}`);
      btn.type = "button";
      btn.addEventListener("click", () => {
        state.bakeoffSelectedId = bid;
        renderBakeoffsDom(hostEl, data, options);
      });
      const topRow = _makeSafeEl("div", "recall-hit-head");
      topRow.appendChild(_makeSafeEl("span", "pill pill-mono", String(r.card_uid || bid)));
      topRow.appendChild(_makeSafeEl("span", "pill pill-ready", t("bakeoff.winner_prefix", { winner: String(r.winner_label || r.winner || "—") })));
      btn.appendChild(topRow);
      const baseShort = String(r.base_commit || "").slice(0, 12) || "—";
      btn.appendChild(_makeSafeEl("div", "list-row-meta", `${t("bakeoff.base_prefix", { sha: baseShort })} · ${String(r.mode || "")} · ${String(r.created_at || "")}`));
      list.appendChild(btn);
    });
    grid.appendChild(list);

    const svgWrap = _makeSafeEl("div", "bakeoff-svg-wrap");
    const svgUri = sanitizeSvgDataUri(selected && selected.scorecard_svg);
    if (svgUri) {
      const img = document.createElement("img");
      img.className = "bakeoff-svg-preview";
      img.src = svgUri;
      img.alt = t("bakeoff.scorecard_alt", { id: String((selected && selected.bakeoff_id) || "scorecard") });
      svgWrap.appendChild(img);
    } else {
      svgWrap.appendChild(_makeSafeEl("div", "empty-state", t("bakeoff.empty")));
    }
    grid.appendChild(svgWrap);
    panel.appendChild(grid);
    hostEl.appendChild(panel);
  }

  function mountBakeoffsSection(hostEl, opts) {
    if (!hostEl || !_HAS_DOCUMENT) return;
    const options = opts && typeof opts === "object" ? opts : {};
    const activeRepo = getActiveRepoId();
    if (RUNTIME.bakeoffs_api && !options.skipFetch && state.bakeoffsRepo !== activeRepo && !state.bakeoffsLoading && !state.bakeoffsError) {
      fetchBakeoffs(false);
    }
    renderBakeoffsDom(hostEl, state.bakeoffsData, {
      loading: state.bakeoffsLoading,
      error: state.bakeoffsError,
      onRefresh: () => fetchBakeoffs(true),
    });
  }

  function buildFactoryRoomChannels(msgs, pres) {
    const channelMap = new Map();
    const validIds = new Set(["all"]);
    (Array.isArray(SNAP && SNAP.epics) ? SNAP.epics : []).forEach((ep) => {
      if (ep && ep.id) {
        const eid = String(ep.id);
        validIds.add(eid);
        channelMap.set(eid, { id: eid, msgCount: 0, activeAgents: 0 });
      }
    });
    (Array.isArray(msgs) ? msgs : []).forEach((m) => {
      const eid = String((m && (m.epic || m.to_epic)) || "").trim();
      if (!eid) return;
      validIds.add(eid);
      if (!channelMap.has(eid)) channelMap.set(eid, { id: eid, msgCount: 0, activeAgents: 0 });
      channelMap.get(eid).msgCount += 1;
    });
    (Array.isArray(pres) ? pres : []).forEach((p) => {
      const eid = String((p && p.epic) || "").trim();
      if (!eid) return;
      validIds.add(eid);
      if (!channelMap.has(eid)) channelMap.set(eid, { id: eid, msgCount: 0, activeAgents: 0 });
      channelMap.get(eid).activeAgents += 1;
    });
    const channels = Array.from(channelMap.values()).sort((a, b) => {
      if (b.activeAgents !== a.activeAgents) return b.activeAgents - a.activeAgents;
      if (b.msgCount !== a.msgCount) return b.msgCount - a.msgCount;
      return naturalCmp(a.id, b.id);
    });
    return {
      validIds,
      totalMsgs: Array.isArray(msgs) ? msgs.length : 0,
      totalActiveAgents: Array.isArray(pres) ? pres.length : 0,
      channels,
    };
  }

  function renderFactoryRoomChannelsDom(hostEl, channelState, activeChannel) {
    if (!hostEl || !_HAS_DOCUMENT) return;
    while (hostEl.firstChild) hostEl.removeChild(hostEl.firstChild);

    const makeChip = (id, label, msgCount, activeCount) => {
      const btn = _makeSafeEl("button", "room-channel-chip");
      btn.type = "button";
      btn.setAttribute("aria-pressed", activeChannel === id ? "true" : "false");
      btn.setAttribute("data-room-channel", id);
      btn.appendChild(_makeSafeEl("span", "", label));
      btn.appendChild(_makeSafeEl("span", "tab-count", String(msgCount)));
      if (activeCount > 0) {
        btn.appendChild(_makeSafeEl("span", "pill pill-claimed", t("board.room_agents_active", { count: activeCount })));
      }
      btn.addEventListener("click", () => {
        state.roomChannel = id;
        state.boardReplyEpic = "";
        renderBoard();
      });
      return btn;
    };

    hostEl.appendChild(makeChip("all", t("board.room_channel_all"), channelState.totalMsgs, channelState.totalActiveAgents));
    channelState.channels.forEach((ch) => {
      hostEl.appendChild(makeChip(ch.id, `#${ch.id}`, ch.msgCount, ch.activeAgents));
    });
  }

  function renderRoomMessageBodyDom(hostEl, messageText, epicHint) {
    if (!hostEl || !_HAS_DOCUMENT) return;
    while (hostEl.firstChild) hostEl.removeChild(hostEl.firstChild);
    const text = String(messageText || "");
    const tokenRe = /\b(?:EPIC_[A-Z0-9_]+\/)?(?:[A-Z]{1,4}\d*-\d+(?:-[A-Za-z0-9]+)?|BUG-\d+)\b/g;
    let lastIdx = 0;
    let m;
    while ((m = tokenRe.exec(text)) !== null) {
      if (m.index > lastIdx) {
        hostEl.appendChild(document.createTextNode(text.slice(lastIdx, m.index)));
      }
      const rawTok = m[0];
      let targetUid = null;
      if (rawTok.includes("/")) {
        const found = itemByUid(rawTok);
        if (found) targetUid = found.uid;
      } else {
        targetUid = findItemUidByCardRef(epicHint && epicHint !== "all" ? epicHint : "", rawTok);
      }
      if (targetUid) {
        const badge = _makeSafeEl("button", "room-card-badge", rawTok);
        badge.type = "button";
        badge.setAttribute("data-open-item", targetUid);
        hostEl.appendChild(badge);
      } else {
        hostEl.appendChild(document.createTextNode(rawTok));
      }
      lastIdx = m.index + rawTok.length;
    }
    if (lastIdx < text.length) {
      hostEl.appendChild(document.createTextNode(text.slice(lastIdx)));
    }
  }

  // --- v1.7.0: Autopilot & Safety Kernel Control Panel ---
  const escHtml = esc;

  function _normalizeAutopilotBand(rawBand) {
    const b = String(rawBand || "green").trim().toLowerCase();
    return (b === "amber" || b === "orange" || b === "red") ? b : "green";
  }

  function formatAutopilotBandLabel(band) {
    const b = _normalizeAutopilotBand(band);
    if (b === "amber") return t("autopilot.band_amber");
    if (b === "orange") return t("autopilot.band_orange");
    if (b === "red") return t("autopilot.band_red");
    return t("autopilot.band_green");
  }

  function formatAutopilotActionLabel(action) {
    const a = String(action || "allow_full").trim().toLowerCase();
    if (a === "downshift_worker") return t("autopilot.action_downshift_worker");
    if (a === "freeze_new_launches") return t("autopilot.action_freeze_new_launches");
    if (a === "hard_halt") return t("autopilot.action_hard_halt");
    return t("autopilot.action_allow_full");
  }

  function syncAutopilotControlPill() {
    if (!_HAS_DOCUMENT) return;
    const pill = document.getElementById("autopilotStatusPill");
    if (!pill) return;
    const data = state.autopilotData;
    if (!RUNTIME || !RUNTIME.autopilot_status_api || !data) {
      pill.hidden = true;
      return;
    }
    const ks = data.kill_switch || {};
    const budget = data.budget || {};
    const agents = Array.isArray(data.agents) ? data.agents : [];
    const band = _normalizeAutopilotBand(budget.spend_band);
    const spent = Number(budget.spent_usd || 0);
    const isActive = Boolean(ks.active) || band !== "green" || agents.length > 0 || spent > 0;
    if (!isActive) {
      pill.hidden = true;
      return;
    }
    pill.hidden = false;
    pill.classList.remove("is-green", "is-amber", "is-orange", "is-red");
    if (ks.active) {
      pill.classList.add("is-red");
      pill.textContent = `🛑 ${t("autopilot.pill_kill_active")}`;
    } else {
      const ratioVal = Number(budget.ratio || 0);
      const pct = typeof budget.pct === "number" ? budget.pct : Math.round(Math.max(0, Math.min(100, ratioVal * 100)) * 10) / 10;
      pill.classList.add(`is-${band}`);
      pill.textContent = t("autopilot.pill_budget", {
        band: formatAutopilotBandLabel(band),
        pct: formatLocalizedNumber(pct),
      });
    }
  }

  async function fetchAutopilotStatus(force) {
    if (!RUNTIME || !RUNTIME.autopilot_status_api) return null;
    const activeRepo = getActiveRepoId();
    if (!force && state.autopilotData && state.autopilotRepo === activeRepo) {
      syncAutopilotControlPill();
      return state.autopilotData;
    }
    if (state.autopilotLoading) return null;
    state.autopilotLoading = true;
    state.autopilotError = "";
    try {
      const res = await fetch(RUNTIME.autopilot_status_api, { cache: "no-store" });
      const data = await res.json();
      if (!res.ok || !data || data.ok === false) {
        state.autopilotError = (data && data.message) || t("autopilot.load_failed");
        return null;
      }
      state.autopilotData = data;
      state.autopilotRepo = activeRepo;
      syncAutopilotControlPill();
      return data;
    } catch (_err) {
      state.autopilotError = t("autopilot.load_failed");
      return null;
    } finally {
      state.autopilotLoading = false;
      syncAutopilotControlPill();
      if (_HAS_DOCUMENT && state.tab === "module" && state.activeModule === "autopilot") {
        const host = document.getElementById("panel-module");
        if (host) renderModuleView("autopilot", host, SNAP, { setTab, renderReasoning });
      }
    }
  }

  async function submitAutopilotKillSwitch(action) {
    if (!RUNTIME || !RUNTIME.writable || !RUNTIME.autopilot_kill_switch_api) return null;
    const act = String(action || "").trim().toLowerCase();
    if (act === "trigger" && !state.autopilotKillConfirm) {
      showToast(t("autopilot.kill_confirm_required"), "warn");
      return null;
    }
    if (state.autopilotKillSubmitting) return null;
    state.autopilotKillSubmitting = true;
    try {
      const payload = {
        action: act,
        reason: String(state.autopilotKillReason || "").trim(),
        grace_seconds: 5.0,
      };
      const { res, data } = await apiPostJson(RUNTIME.autopilot_kill_switch_api, payload);
      if (!res.ok || !data || data.ok === false) {
        showToast((data && data.message) || t("autopilot.kill_action_failed"), "danger");
        return null;
      }
      if (data.status && typeof data.status === "object") {
        state.autopilotData = data.status;
        state.autopilotRepo = getActiveRepoId();
      }
      if (act === "trigger") {
        state.autopilotKillConfirm = false;
        showToast(t("autopilot.kill_triggered_toast"), "warn");
      } else {
        state.autopilotKillReason = "";
        showToast(t("autopilot.kill_cleared_toast"), "ok");
      }
      syncAutopilotControlPill();
      if (_HAS_DOCUMENT && state.tab === "module" && state.activeModule === "autopilot") {
        const host = document.getElementById("panel-module");
        if (host) renderModuleView("autopilot", host, SNAP, { setTab, renderReasoning });
      }
      void refreshSnapshot(true);
      return data;
    } catch (_err) {
      showToast(t("autopilot.kill_action_failed"), "danger");
      return null;
    } finally {
      state.autopilotKillSubmitting = false;
    }
  }

  function renderAutopilotModuleBody(dataOpt) {
    const data = dataOpt && typeof dataOpt === "object" ? dataOpt : state.autopilotData;
    const headerBar = `
      <div class="panel" style="margin-block-end:14px">
        <div class="ap-card-head">
          <div>
            <h2 class="ap-card-title">${escHtml(t("autopilot.panel_title"))}</h2>
            <div style="font-size:12px;color:var(--text-secondary)">${escHtml(t("autopilot.subtitle"))}</div>
          </div>
          ${RUNTIME && RUNTIME.autopilot_status_api
            ? `<button type="button" class="btn btn-sm" id="apRefreshBtn" data-ap-refresh="1">↻ ${escHtml(t("common.refresh"))}</button>`
            : ""}
        </div>
      </div>
    `;

    if ((!RUNTIME || !RUNTIME.autopilot_status_api) && !data) {
      return `${headerBar}<div class="dirty-diff-banner is-warn">${escHtml(t("autopilot.live_required"))}</div>`;
    }
    if (state.autopilotLoading && !data) {
      return `${headerBar}<div class="panel"><div class="empty-state">${escHtml(t("autopilot.loading"))}</div></div>`;
    }
    if (state.autopilotError && !data) {
      return `${headerBar}<div class="dirty-diff-banner is-danger">${escHtml(state.autopilotError)}</div>`;
    }

    const ap = data || {};
    const ks = ap.kill_switch || {};
    const budget = ap.budget || {};
    const agents = Array.isArray(ap.agents) ? ap.agents : [];
    const reflex = ap.reflex || {};
    const skills = ap.skills || {};
    const ledger = ap.ledger || {};
    const profiles = Array.isArray(ap.profiles) ? ap.profiles : [];

    // 1. Budget Pacing Gauge
    const band = _normalizeAutopilotBand(budget.spend_band);
    const bandLabel = formatAutopilotBandLabel(band);
    const actionLabel = formatAutopilotActionLabel(budget.action);
    const ratioVal = Number(budget.ratio || 0);
    const pct = typeof budget.pct === "number" ? budget.pct : Math.round(Math.max(0, Math.min(100, ratioVal * 100)) * 10) / 10;
    const spentNum = Number(budget.spent_usd || 0);
    const spentStr = Number.isFinite(spentNum) ? spentNum.toFixed(2) : "0.00";
    const hasCap = budget.cap_usd !== null && budget.cap_usd !== undefined && Number.isFinite(Number(budget.cap_usd));
    const capStr = hasCap ? Number(budget.cap_usd).toFixed(2) : "";
    const budgetMeta = hasCap
      ? t("autopilot.budget_spent_cap", { spent: spentStr, cap: capStr })
      : t("autopilot.budget_uncapped", { spent: spentStr });

    const budgetCardHtml = `
      <div class="ap-card">
        <div class="ap-card-head">
          <h3 class="ap-card-title">${escHtml(t("autopilot.budget_title"))}</h3>
          <span class="pill ap-band-pill is-${escHtml(band)}">${escHtml(bandLabel)}</span>
        </div>
        <div class="ap-gauge-track" role="progressbar" aria-valuenow="${escHtml(String(pct))}" aria-valuemin="0" aria-valuemax="100">
          <div class="ap-gauge-fill is-${escHtml(band)}" style="width:${escHtml(String(Math.max(0, Math.min(100, pct))))}%"></div>
        </div>
        <div class="ap-meta-row">
          <span>${escHtml(budgetMeta)}</span>
          <span class="pill pill-mono">${escHtml(actionLabel)}</span>
        </div>
        ${budget.reason ? `<div style="font-size:12px;color:var(--text-secondary)">${escHtml(String(budget.reason))}</div>` : ""}
      </div>
    `;

    // 2. Global Kill-Switch
    const ksActive = Boolean(ks.active);
    const canWriteKs = Boolean(RUNTIME && RUNTIME.writable && RUNTIME.autopilot_kill_switch_api);
    const ksDesc = ksActive
      ? t("autopilot.kill_active_desc", {
          actor: String(ks.actor || "system"),
          time: String(ks.triggered_at || ks.updated_at || "—"),
          reason: String(ks.reason || "—"),
        })
      : t("autopilot.kill_standby_desc");

    const ksControlsHtml = canWriteKs
      ? `<div class="ap-kill-controls">
          <label for="apKillReasonInput" style="font-size:12px;font-weight:600">${escHtml(t("autopilot.kill_reason_label"))}</label>
          <input id="apKillReasonInput" type="text" class="ap-kill-input" value="${escHtml(state.autopilotKillReason || "")}" placeholder="${escHtml(t("autopilot.kill_reason_placeholder"))}" autocomplete="off">
          ${ksActive
            ? `<div class="ap-kill-actions">
                <button type="button" id="apKillClearBtn" class="btn btn-sm btn-primary"${state.autopilotKillSubmitting ? " disabled" : ""}>${escHtml(t("autopilot.kill_btn_clear"))}</button>
              </div>`
            : `<div class="ap-kill-actions">
                <label class="checkbox-label" style="font-size:12px">
                  <input id="apKillConfirmChk" type="checkbox"${state.autopilotKillConfirm ? " checked" : ""}>
                  <span>${escHtml(t("autopilot.kill_confirm_chk"))}</span>
                </label>
                <button type="button" id="apKillTriggerBtn" class="btn btn-sm ap-kill-btn"${state.autopilotKillSubmitting ? " disabled" : ""}>🛑 ${escHtml(t("autopilot.kill_btn_trigger"))}</button>
              </div>`}
        </div>`
      : `<div style="font-size:12px;color:var(--text-secondary)">${escHtml(t("autopilot.kill_readonly_note"))}</div>`;

    const killCardHtml = `
      <div class="ap-card ap-kill-card${ksActive ? " is-active" : ""}">
        <div class="ap-card-head">
          <h3 class="ap-card-title">${escHtml(t("autopilot.kill_title"))}</h3>
          <span class="pill ${ksActive ? "pill-danger" : "pill-ready"}">${escHtml(ksActive ? t("autopilot.kill_active_badge") : t("autopilot.kill_armed_badge"))}</span>
        </div>
        ${ks.corrupted ? `<div class="dirty-diff-banner is-danger">${escHtml(t("autopilot.kill_corrupted_note"))}</div>` : ""}
        <div style="font-size:12.5px;color:var(--text-primary);overflow-wrap:anywhere">${escHtml(ksDesc)}</div>
        ${ksControlsHtml}
      </div>
    `;

    // 3. Active Agent Registry
    const agentsBodyHtml = agents.length
      ? `<div class="ap-table-wrap">
          <table class="ap-table">
            <thead>
              <tr>
                <th>${escHtml(t("autopilot.col_agent"))}</th>
                <th>${escHtml(t("autopilot.col_profile"))}</th>
                <th>${escHtml(t("autopilot.col_runner"))}</th>
                <th>${escHtml(t("autopilot.col_band"))}</th>
                <th>${escHtml(t("autopilot.col_pid"))}</th>
                <th>${escHtml(t("autopilot.col_status"))}</th>
              </tr>
            </thead>
            <tbody>
              ${agents
                .map((ag) => {
                  const aBand = ag.budget_band ? _normalizeAutopilotBand(ag.budget_band) : "";
                  const pidStr = ag.pid != null ? `${ag.pid}${ag.pgid != null ? ` / ${ag.pgid}` : ""}` : "—";
                  const managedLbl = ag.managed_by_autopilot ? t("autopilot.agent_managed") : t("autopilot.agent_external");
                  return `<tr>
                    <td><strong>${escHtml(String(ag.agent || ag.key || "—"))}</strong></td>
                    <td><span class="pill pill-mono">${escHtml(String(ag.profile || "—"))}</span></td>
                    <td>${escHtml(String(ag.runner || ag.tool || "—"))}</td>
                    <td>${aBand ? `<span class="pill ap-band-pill is-${escHtml(aBand)}">${escHtml(formatAutopilotBandLabel(aBand))}</span>` : "—"}</td>
                    <td class="pill-mono">${escHtml(pidStr)}</td>
                    <td><span class="pill">${escHtml(String(ag.status || "active"))}</span> <span class="pill pill-mono">${escHtml(managedLbl)}</span></td>
                  </tr>`;
                })
                .join("")}
            </tbody>
          </table>
        </div>`
      : `<div class="empty-state">${escHtml(t("autopilot.agents_empty"))}</div>`;

    const agentsPanelHtml = `
      <div class="ap-card" style="margin-block-end:14px">
        <div class="ap-card-head">
          <h3 class="ap-card-title">${escHtml(t("autopilot.agents_title"))}</h3>
          <span class="pill">${escHtml(formatLocalizedNumber(agents.length))}</span>
        </div>
        ${agentsBodyHtml}
      </div>
    `;

    // 4. Zero-Token Reflex Tree & Admitted Skills
    const reflexCfg = reflex.config || {};
    const reflexRules = Array.isArray(reflex.rules) ? reflex.rules : [];
    const reflexCnt = reflex.counters || {};
    const reflexStatsText = t("autopilot.reflex_stats", {
      evals: formatLocalizedNumber(Number(reflexCnt.total_evaluations || 0)),
      wakes: formatLocalizedNumber(Number(reflexCnt.total_allowed_wakes || 0)),
      suppressed: formatLocalizedNumber(Number(reflexCnt.total_suppressed || 0)),
      hops: formatLocalizedNumber(Number(reflexCnt.total_hop_blocks || 0)),
      cooldowns: formatLocalizedNumber(Number(reflexCnt.total_cooldown_blocks || 0)),
    });
    const reflexRulesHtml = reflexRules.length
      ? `<div class="ap-list">
          ${reflexRules
            .map((r) => {
              const clsTok = String(r.wake_classification || r.classification || "addressed");
              const cdVal = Number(r.cooldown_seconds != null ? r.cooldown_seconds : (reflexCfg.cooldown_seconds || 0));
              const hopVal = Number(r.max_hops != null ? r.max_hops : (reflexCfg.max_reflex_hops || 0));
              const metaTxt = t("autopilot.reflex_rule_meta", {
                classification: clsTok,
                cooldown: formatLocalizedNumber(cdVal),
                hops: formatLocalizedNumber(hopVal),
              });
              return `<div class="ap-list-row">
                <div class="ap-list-row-head">
                  <strong>${escHtml(String(r.id || r.name || "rule"))}</strong>
                  <span class="pill pill-mono">${escHtml(String(r.event_type || "*"))}</span>
                </div>
                <div style="font-size:12px;color:var(--text-secondary)">${escHtml(metaTxt)}</div>
              </div>`;
            })
            .join("")}
        </div>`
      : `<div class="empty-state">${escHtml(t("autopilot.reflex_empty"))}</div>`;

    const reflexCardHtml = `
      <div class="ap-card">
        <div class="ap-card-head">
          <h3 class="ap-card-title">${escHtml(t("autopilot.reflex_title"))}</h3>
          <span class="pill pill-mono">${escHtml(t("autopilot.reflex_rules_count", {
            enabled: formatLocalizedNumber(Number(reflexCfg.enabled_rules_count || 0)),
            total: formatLocalizedNumber(Number(reflexCfg.rules_count || reflexRules.length)),
          }))}</span>
        </div>
        <div style="font-size:12px;color:var(--text-secondary)">${escHtml(reflexStatsText)}</div>
        ${reflexRulesHtml}
      </div>
    `;

    const admittedSkills = Array.isArray(skills.admitted_skills) ? skills.admitted_skills : [];
    const observations = Array.isArray(skills.observations) ? skills.observations : [];
    const verifiedSet = new Set(Array.isArray(skills.verified_ids) ? skills.verified_ids : []);
    const tamperedIds = new Set(
      (Array.isArray(skills.tampered) ? skills.tampered : []).map((it) => (typeof it === "string" ? it : String((it && it.skill_id) || "")))
    );
    const skillsSummaryText = t("autopilot.skills_summary", {
      admitted: formatLocalizedNumber(Number(skills.admitted_count || admittedSkills.length)),
      verified: formatLocalizedNumber(Number(skills.verified_count || 0)),
      quarantined: formatLocalizedNumber(Number(skills.quarantined_count || 0)),
      tampered: formatLocalizedNumber(Number(skills.tampered_count || 0)),
    });
    const skillRowsHtml = [
      ...admittedSkills.map((sk) => {
        const sid = String(sk.skill_id || sk.id || "skill");
        const isTampered = tamperedIds.has(sid);
        const isVerified = verifiedSet.has(sid) && !isTampered;
        const badgeHtml = isTampered
          ? `<span class="pill pill-danger">${escHtml(t("autopilot.skill_tampered_badge"))}</span>`
          : `<span class="pill ${isVerified ? "pill-ready" : "pill-mono"}">${escHtml(t("autopilot.skill_verified_badge"))}</span>`;
        return `<div class="ap-list-row">
          <div class="ap-list-row-head">
            <strong>${escHtml(String(sk.name || sid))}</strong>
            ${badgeHtml}
          </div>
          <div style="font-size:11.5px;color:var(--text-secondary)" class="pill-mono">${escHtml(String(sk.sha256 || "").slice(0, 16))}</div>
        </div>`;
      }),
      ...observations.map((obs) => {
        const oid = String(obs.observation_id || obs.skill_id || "obs");
        return `<div class="ap-list-row">
          <div class="ap-list-row-head">
            <span>${escHtml(String(obs.name || obs.title || obs.summary || oid))}</span>
            <span class="pill pill-held">${escHtml(t("autopilot.skill_quarantined_badge"))}</span>
          </div>
        </div>`;
      }),
    ].join("");

    const skillsCardHtml = `
      <div class="ap-card">
        <div class="ap-card-head">
          <h3 class="ap-card-title">${escHtml(t("autopilot.skills_title"))}</h3>
        </div>
        <div style="font-size:12px;color:var(--text-secondary)">${escHtml(skillsSummaryText)}</div>
        ${skillRowsHtml ? `<div class="ap-list">${skillRowsHtml}</div>` : `<div class="empty-state">${escHtml(t("autopilot.skills_empty"))}</div>`}
      </div>
    `;

    // 5. ResultsLedger & Capability Profiles
    const wins = Number(ledger.total_wins || 0);
    const losses = Number(ledger.total_losses || 0);
    const winRatePct = Math.round(Number(ledger.win_rate || 0) * 1000) / 10;
    const ledgerRecent = Array.isArray(ledger.recent) ? ledger.recent : [];
    const ledgerSummaryText = t("autopilot.ledger_summary", {
      wins: formatLocalizedNumber(wins),
      losses: formatLocalizedNumber(losses),
      rate: formatLocalizedNumber(winRatePct),
    });
    const ledgerRowsHtml = ledgerRecent.length
      ? `<div class="ap-list">
          ${ledgerRecent
            .map((entry) => {
              const isWin = String(entry.outcome || "").toLowerCase() === "win";
              return `<div class="ap-list-row">
                <div class="ap-list-row-head">
                  <span class="pill ${isWin ? "pill-ready" : "pill-danger"}">${escHtml(isWin ? t("autopilot.outcome_win") : t("autopilot.outcome_loss"))}</span>
                  <span class="pill pill-mono">${escHtml(String(entry.card_uid || entry.card_id || "—"))}</span>
                </div>
                <div style="font-size:12px;color:var(--text-primary)">${escHtml(String(entry.summary || entry.reason || "—"))}</div>
                <div style="font-size:11px;color:var(--text-muted)">${escHtml(String(entry.recorded_at || ""))}</div>
              </div>`;
            })
            .join("")}
        </div>`
      : `<div class="empty-state">${escHtml(t("autopilot.ledger_empty"))}</div>`;

    const ledgerCardHtml = `
      <div class="ap-card">
        <div class="ap-card-head">
          <h3 class="ap-card-title">${escHtml(t("autopilot.ledger_title"))}</h3>
        </div>
        <div style="font-size:12px;color:var(--text-secondary)">${escHtml(ledgerSummaryText)}</div>
        ${ledgerRowsHtml}
      </div>
    `;

    const profilesRowsHtml = profiles.length
      ? `<div class="ap-list">
          ${profiles
            .map((pr) => {
              const metaTxt = t("autopilot.profiles_meta", {
                allow: formatLocalizedNumber(Number(pr.allow_count || 0)),
                deny: formatLocalizedNumber(Number(pr.deny_count || 0)),
                workers: formatLocalizedNumber(Number(pr.max_workers || 1)),
              });
              return `<div class="ap-list-row">
                <div class="ap-list-row-head">
                  <strong>${escHtml(String(pr.name || "profile"))}</strong>
                  <span class="pill pill-mono">${escHtml(String(pr.source || "builtin"))}</span>
                </div>
                <div style="font-size:12px;color:var(--text-secondary)">${escHtml(metaTxt)}</div>
                ${pr.description ? `<div style="font-size:11.5px;color:var(--text-muted)">${escHtml(String(pr.description))}</div>` : ""}
              </div>`;
            })
            .join("")}
        </div>`
      : "";

    const profilesCardHtml = `
      <div class="ap-card">
        <div class="ap-card-head">
          <h3 class="ap-card-title">${escHtml(t("autopilot.profiles_title"))}</h3>
          <span class="pill">${escHtml(formatLocalizedNumber(profiles.length))}</span>
        </div>
        ${profilesRowsHtml}
      </div>
    `;

    return `
      ${headerBar}
      <div class="ap-grid-2">${budgetCardHtml}${killCardHtml}</div>
      ${agentsPanelHtml}
      <div class="ap-grid-2">${reflexCardHtml}${skillsCardHtml}</div>
      <div class="ap-grid-2">${ledgerCardHtml}${profilesCardHtml}</div>
    `;
  }

  function bindAutopilotModuleEvents(containerEl) {
    if (!containerEl) return;
    const refBtn = containerEl.querySelector("#apRefreshBtn");
    if (refBtn) {
      refBtn.addEventListener("click", () => {
        void fetchAutopilotStatus(true);
      });
    }
    const reasonInput = containerEl.querySelector("#apKillReasonInput");
    if (reasonInput) {
      reasonInput.addEventListener("input", () => {
        state.autopilotKillReason = reasonInput.value;
      });
    }
    const confirmChk = containerEl.querySelector("#apKillConfirmChk");
    if (confirmChk) {
      confirmChk.addEventListener("change", () => {
        state.autopilotKillConfirm = Boolean(confirmChk.checked);
      });
    }
    const triggerBtn = containerEl.querySelector("#apKillTriggerBtn");
    if (triggerBtn) {
      triggerBtn.addEventListener("click", () => {
        void submitAutopilotKillSwitch("trigger");
      });
    }
    const clearBtn = containerEl.querySelector("#apKillClearBtn");
    if (clearBtn) {
      clearBtn.addEventListener("click", () => {
        void submitAutopilotKillSwitch("clear");
      });
    }
  }

  if (typeof module !== "undefined" && module.exports) {
    module.exports = {
      resolveTrustTier,
      isPathWithinRepoRoot,
      safeCursorFileUri,
      safeUrl,
      inlineMd,
      renderMarkdown,
      cardQueueSortKey,
      compareQueueCards,
      sortKanbanItems,
      buildKanbanRecentlyAddedItems,
      buildKanbanRecentlyAddedColumn,
      renderKanbanCard,
      slugifyStreamId,
      isStreamDeletable,
      getDefaultStreamColor,
      getEligibleReassignTargetStreams,
      countStreamCardsForDelete,
      formatStreamCreateSuccessToast,
      formatStreamDeleteSuccessToast,
      renderKanban,
      openCreateStreamModal,
      openDeleteStreamModal,
      isChatFabHidden,
      setChatFabHidden,
      findPriorityTies,
      getLocalIdentity,
      getLocalHandle,
      normalizeHostname,
      collectTeamMembers,
      rebuildSnapIndex,
      itemByUid,
      decisionByUid,
      findItemUidByCardRef,
      evaluateCardClaimLiveness,
      normalizeTsToUtc,
      mergeChronologyEvents,
      buildTabExportPayload,
      buildTabExportMarkdown,
      resolveCssColorMix,
      stripDangerousHtmlFromString,
      serializeHtmlToForeignObjectSvg,
      incrementFetchSeq,
      getFetchSeq,
      formatTelemetrySummary,
      isActionableBoardMessage,
      fnv1a32,
      resolveNodeDisplayAgent,
      renderProgressMapLegendHtml,
      getActorColorIndex,
      getActorColorVar,
      validateEmbedHttpsUrl,
      sanitizeEmbedBaseUrl,
      loadDocMarkdown,
      refreshSnapshot,
      _applyControlResponse,
      docCache,
      state,
      buildProgressMapData,
      parseRecencyEpochMs,
      pickPresentEpic,
      pickHighestNumberEpicId,
      pickLatestActiveEpicId,
      pickRecentEpicId,
      pickLatestEpicId,
      pickJumpToNowTarget,
      pickDefaultProgressMapEpic,
      isCardActivelyExecutingByAgent,
      collectLiveSwarmContext,
      buildActiveEpicsProgressModel,
      renderActiveEpicsProgressPanelHtml,
      formatGanttAxisLabel,
      handleServerVersionPayload,
      renderUpstreamReleaseBanner,
      isUpstreamUpdateOptIn,
      setUpstreamUpdateOptIn,
      checkUpstreamUpdates,
      resetRepoFocusState,
      parseRealTimestampMs,
      buildSubwayMapSvgString,
      buildCompletionGridSvgString,
      buildGanttTimelineSvgString,
      buildEmbedSnippets,
      buildModuleViewHtml,
      normalizeLocale,
      detectBrowserLocale,
      getLocalesMeta,
      getLocaleMeta,
      getCurrentLocale,
      t,
      formatLocalizedNumber,
      formatLocalizedDate,
      applyStaticI18n,
      loadLocaleCatalog,
      setLocale,
      openSettingsModal,
      updateHeader,
      renderPrivacyBadgeHtml,
      shouldShowDirtyDiffPanel,
      renderDirtyDiffDom,
      getProofReadinessData,
      classifyCardProofReadiness,
      renderProofReadinessCardPanelHtml,
      renderGithubBridgeModuleBody,
      buildReplayDownloadUrl,
      openReplayModal,
      formatWorktreeProviderLabel,
      formatWorktreeMergeStatus,
      renderWorktreeHealthDom,
      renderCardAttemptsDom,
      openRewindCardModal,
      formatFinopsUsd,
      formatFinopsRate,
      formatFinopsDuration,
      renderFinopsLeaderboardDom,
      renderFinops,
      sanitizeSvgDataUri,
      getCardWakeTriggerInfo,
      buildFactoryRoomChannels,
      renderBoard,
      formatAutopilotBandLabel,
      formatAutopilotActionLabel,
      syncAutopilotControlPill,
      renderAutopilotModuleBody,
      fetchAutopilotStatus,
      submitAutopilotKillSwitch,
      __EOS_I18N_API__,
      __EOS_POPOUT_API__,
      setTestSnapshot: (nextSnap) => {
        SNAP = nextSnap || SNAP;
        return rebuildSnapIndex(SNAP);
      },
    };
  }

  if (_HAS_DOCUMENT) {
    init();
  }
})();
