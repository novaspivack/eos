/* SwarmCNS Public Progress Map Web Component (<cns-progress-map>)
 * Zero-CDN, Shadow-DOM, safe DOM/SVG construction (no HTML string injection).
 */
(function (rootScope) {
  "use strict";

  var SVG_NS = "http://www.w3.org/2000/svg";
  var VALID_MODES = ["subway", "grid", "gantt"];
  var VALID_COLORS = ["status", "actor"];
  var VALID_THEMES = ["auto", "light", "dark"];
  var VALID_LOCALES = ["en", "es", "fr", "de", "pt", "ja", "zh", "zh-TW", "ar", "ko", "hi", "it", "nl", "he"];
  var RTL_LOCALES = { ar: true, he: true };

  var WIDGET_I18N = {
    en: {
      default_title: "SwarmCNS Community Swarm Progress",
      loading: "Loading public progress...",
      waiting: "Waiting for public-status.json...",
      invalid_src: "Invalid status source URL (only relative paths or https:// URLs are allowed).",
      load_error: "Unable to load public status: {err}",
      progress_sub: "{done}/{total} cards done ({pct}%)",
      subway: "Subway Map",
      grid: "Completion Grid",
      gantt: "Gantt Timeline",
      status: "Status",
      actor: "Actor",
      apply: "Apply to Join Swarm",
      epics: "Epics",
      in_progress: "In Progress",
      ready: "Ready",
      blocked: "Blocked",
      lean_sorrys: "Lean sorrys",
      experiments: "Experiments",
      unassigned: "unassigned",
      status_lbl: "status",
      stage_lbl: "stage",
      actor_lbl: "actor",
      aria_subway: "SwarmCNS Subway Progress Map"
    },
    es: {
      default_title: "Progreso del Enjambre Comunitario SwarmCNS",
      loading: "Cargando progreso público...",
      waiting: "Esperando public-status.json...",
      invalid_src: "URL de origen no válida (solo se permiten rutas relativas o URLs https:// únicamente).",
      load_error: "No se puede cargar el estado público: {err}",
      progress_sub: "{done}/{total} tarjetas completadas ({pct}%)",
      subway: "Mapa de Metro",
      grid: "Cuadrícula de Avance",
      gantt: "Línea de Gantt",
      status: "Estado",
      actor: "Agente",
      apply: "Solicitar Unirse",
      epics: "Épicas",
      in_progress: "En progreso",
      ready: "Listas",
      blocked: "Bloqueadas",
      lean_sorrys: "Sorrys Lean",
      experiments: "Experimentos",
      unassigned: "sin asignar",
      status_lbl: "estado",
      stage_lbl: "etapa",
      actor_lbl: "actor",
      aria_subway: "Mapa de progreso de metro SwarmCNS"
    },
    fr: {
      default_title: "Progression de l'Essaim Communautaire SwarmCNS",
      loading: "Chargement de la progression publique...",
      waiting: "En attente de public-status.json...",
      invalid_src: "URL source invalide (seuls les chemins relatifs ou https:// sont autorisés).",
      load_error: "Impossible de charger le statut public : {err}",
      progress_sub: "{done}/{total} cartes terminées ({pct}%)",
      subway: "Plan Métro",
      grid: "Grille d'Achèvement",
      gantt: "Chronologie Gantt",
      status: "Statut",
      actor: "Acteur",
      apply: "Postuler à l'Essaim",
      epics: "Épiques",
      in_progress: "En cours",
      ready: "Prêtes",
      blocked: "Bloquées",
      lean_sorrys: "Sorrys Lean",
      experiments: "Expériences",
      unassigned: "non assigné",
      status_lbl: "statut",
      stage_lbl: "étape",
      actor_lbl: "acteur",
      aria_subway: "Plan métro de progression SwarmCNS"
    },
    de: {
      default_title: "SwarmCNS Community-Schwarm-Fortschritt",
      loading: "Öffentlicher Fortschritt wird geladen...",
      waiting: "Warte auf public-status.json...",
      invalid_src: "Ungültige Quell-URL (nur relative Pfade oder https:// erlaubt).",
      load_error: "Öffentlicher Status konnte nicht geladen werden: {err}",
      progress_sub: "{done}/{total} Karten erledigt ({pct}%)",
      subway: "Liniennetz",
      grid: "Fortschrittsraster",
      gantt: "Gantt-Zeitachse",
      status: "Status",
      actor: "Akteur",
      apply: "Für Schwarm bewerben",
      epics: "Epics",
      in_progress: "In Arbeit",
      ready: "Bereit",
      blocked: "Blockiert",
      lean_sorrys: "Lean-Sorrys",
      experiments: "Experimente",
      unassigned: "nicht zugewiesen",
      status_lbl: "Status",
      stage_lbl: "Phase",
      actor_lbl: "Akteur",
      aria_subway: "SwarmCNS Liniennetz-Fortschrittskarte"
    },
    pt: {
      default_title: "Progresso do Enxame Comunitário SwarmCNS",
      loading: "Carregando progresso público...",
      waiting: "Aguardando public-status.json...",
      invalid_src: "URL de origem inválida (apenas caminhos relativos ou URLs https:// são permitidos).",
      load_error: "Não foi possível carregar o status público: {err}",
      progress_sub: "{done}/{total} cartões concluídos ({pct}%)",
      subway: "Mapa de Metrô",
      grid: "Grade de Conclusão",
      gantt: "Linha Gantt",
      status: "Status",
      actor: "Ator",
      apply: "Candidatar-se",
      epics: "Épicos",
      in_progress: "Em andamento",
      ready: "Prontos",
      blocked: "Bloqueados",
      lean_sorrys: "Sorrys Lean",
      experiments: "Experimentos",
      unassigned: "não atribuído",
      status_lbl: "status",
      stage_lbl: "etapa",
      actor_lbl: "ator",
      aria_subway: "Mapa de metrô de progresso SwarmCNS"
    },
    ja: {
      default_title: "SwarmCNS コミュニティスウォーム進捗",
      loading: "公開進捗を読み込み中...",
      waiting: "public-status.json を待機中...",
      invalid_src: "無効なソースURLです（相対パスまたは https:// のみ許可）。",
      load_error: "公開ステータスを読み込めません: {err}",
      progress_sub: "{done}/{total} カード完了 ({pct}%)",
      subway: "路線図",
      grid: "完了グリッド",
      gantt: "ガントタイムライン",
      status: "ステータス",
      actor: "担当",
      apply: "参加を申請",
      epics: "エピック",
      in_progress: "進行中",
      ready: "準備完了",
      blocked: "ブロック中",
      lean_sorrys: "Lean sorry",
      experiments: "実験",
      unassigned: "未割り当て",
      status_lbl: "状態",
      stage_lbl: "ステージ",
      actor_lbl: "担当",
      aria_subway: "SwarmCNS 路線図進捗マップ"
    },
    zh: {
      default_title: "SwarmCNS 社区蜂群进度",
      loading: "正在加载公开进度...",
      waiting: "正在等待 public-status.json...",
      invalid_src: "无效的状态源 URL（仅允许相对路径或 https:// URL）。",
      load_error: "无法加载公开状态: {err}",
      progress_sub: "已完成 {done}/{total} 张卡片 ({pct}%)",
      subway: "地铁图",
      grid: "完成网格",
      gantt: "甘特时间线",
      status: "状态",
      actor: "执行者",
      apply: "申请加入蜂群",
      epics: "史诗",
      in_progress: "进行中",
      ready: "就绪",
      blocked: "已阻塞",
      lean_sorrys: "Lean sorry",
      experiments: "实验",
      unassigned: "未分配",
      status_lbl: "状态",
      stage_lbl: "阶段",
      actor_lbl: "执行者",
      aria_subway: "SwarmCNS 地铁进度图"
    },
    "zh-TW": {
      default_title: "SwarmCNS 社群蜂群進度",
      loading: "正在載入公開進度...",
      waiting: "正在等待 public-status.json...",
      invalid_src: "無效的狀態來源 URL（僅允許相對路徑或 https:// URL）。",
      load_error: "無法載入公開狀態: {err}",
      progress_sub: "已完成 {done}/{total} 張卡片 ({pct}%)",
      subway: "地鐵圖",
      grid: "完成網格",
      gantt: "甘特時間線",
      status: "狀態",
      actor: "執行者",
      apply: "申請加入蜂群",
      epics: "史詩",
      in_progress: "進行中",
      ready: "就緒",
      blocked: "已阻塞",
      lean_sorrys: "Lean sorry",
      experiments: "實驗",
      unassigned: "未指派",
      status_lbl: "狀態",
      stage_lbl: "階段",
      actor_lbl: "執行者",
      aria_subway: "SwarmCNS 地鐵進度圖"
    },
    ar: {
      default_title: "تقدم سرب مجتمع SwarmCNS",
      loading: "جارٍ تحميل التقدم العام...",
      waiting: "في انتظار public-status.json...",
      invalid_src: "عنوان مصدر غير صالح (يُسمح فقط بالمسارات النسبية أو روابط https:// فقط).",
      load_error: "تعذر تحميل الحالة العامة: {err}",
      progress_sub: "اكتمل {done}/{total} بطاقة ({pct}%)",
      subway: "خريطة المترو",
      grid: "شبكة الإنجاز",
      gantt: "الجدول الزمني غانت",
      status: "الحالة",
      actor: "المنفذ",
      apply: "التقدم للانضمام",
      epics: "الملاحم",
      in_progress: "قيد التنفيذ",
      ready: "جاهز",
      blocked: "محظور",
      lean_sorrys: "Lean sorrys",
      experiments: "التجارب",
      unassigned: "غير معين",
      status_lbl: "الحالة",
      stage_lbl: "المرحلة",
      actor_lbl: "المنفذ",
      aria_subway: "خريطة مترو لتقدم SwarmCNS"
    },
    ko: {
      default_title: "SwarmCNS 커뮤니티 스웜 진행 현황",
      loading: "공개 진행 현황 불러오는 중...",
      waiting: "public-status.json 대기 중...",
      invalid_src: "잘못된 소스 URL입니다(상대 경로 또는 https:// URL만 허용).",
      load_error: "공개 상태를 불러올 수 없습니다: {err}",
      progress_sub: "{done}/{total} 카드 완료 ({pct}%)",
      subway: "지하철 노선도",
      grid: "완료 그리드",
      gantt: "간트 타임라인",
      status: "상태",
      actor: "수행자",
      apply: "스웜 참여 신청",
      epics: "에픽",
      in_progress: "진행 중",
      ready: "준비됨",
      blocked: "차단됨",
      lean_sorrys: "Lean sorry",
      experiments: "실험",
      unassigned: "미할당",
      status_lbl: "상태",
      stage_lbl: "단계",
      actor_lbl: "수행자",
      aria_subway: "SwarmCNS 노선도 진행 맵"
    },
    hi: {
      default_title: "SwarmCNS कम्युनिटी स्वार्म प्रगति",
      loading: "सार्वजनिक प्रगति लोड हो रही है...",
      waiting: "public-status.json की प्रतीक्षा...",
      invalid_src: "अमान्य स्रोत URL (केवल सापेक्ष पथ या https:// अनुमत हैं)।",
      load_error: "सार्वजनिक स्थिति लोड नहीं हो सकी: {err}",
      progress_sub: "{done}/{total} कार्ड पूर्ण ({pct}%)",
      subway: "सबवे मैप",
      grid: "पूर्णता ग्रिड",
      gantt: "गैंट टाइमलाइन",
      status: "स्थिति",
      actor: "कर्ता",
      apply: "स्वार्म से जुड़ें",
      epics: "एपिक्स",
      in_progress: "प्रगति पर",
      ready: "तैयार",
      blocked: "अवरुद्ध",
      lean_sorrys: "Lean sorrys",
      experiments: "प्रयोग",
      unassigned: "अनिर्दिष्ट",
      status_lbl: "स्थिति",
      stage_lbl: "चरण",
      actor_lbl: "कर्ता",
      aria_subway: "SwarmCNS सबवे प्रगति मानचित्र"
    },
    it: {
      default_title: "Avanzamento Sciame Comunitario SwarmCNS",
      loading: "Caricamento avanzamento pubblico...",
      waiting: "In attesa di public-status.json...",
      invalid_src: "URL sorgente non valido (sono consentiti solo percorsi relativi o URL https:// validi).",
      load_error: "Impossibile caricare lo stato pubblico: {err}",
      progress_sub: "{done}/{total} schede completate ({pct}%)",
      subway: "Mappa Metro",
      grid: "Griglia Completamento",
      gantt: "Timeline Gantt",
      status: "Stato",
      actor: "Attore",
      apply: "Candidati allo Sciame",
      epics: "Epic",
      in_progress: "In corso",
      ready: "Pronte",
      blocked: "Bloccate",
      lean_sorrys: "Sorry Lean",
      experiments: "Esperimenti",
      unassigned: "non assegnato",
      status_lbl: "stato",
      stage_lbl: "fase",
      actor_lbl: "attore",
      aria_subway: "Mappa metro avanzamento SwarmCNS"
    },
    nl: {
      default_title: "SwarmCNS Community Swarm-voortgang",
      loading: "Openbare voortgang laden...",
      waiting: "Wachten op public-status.json...",
      invalid_src: "Ongeldige bron-URL (alleen relatieve paden of https:// toegestaan).",
      load_error: "Kan openbare status niet laden: {err}",
      progress_sub: "{done}/{total} kaarten voltooid ({pct}%)",
      subway: "Metrokaart",
      grid: "Voltooiingsraster",
      gantt: "Gantt-tijdlijn",
      status: "Status",
      actor: "Actor",
      apply: "Aanmelden voor Swarm",
      epics: "Epics",
      in_progress: "Bezig",
      ready: "Gereed",
      blocked: "Geblokkeerd",
      lean_sorrys: "Lean sorrys",
      experiments: "Experimenten",
      unassigned: "niet toegewezen",
      status_lbl: "status",
      stage_lbl: "fase",
      actor_lbl: "actor",
      aria_subway: "SwarmCNS Metro-voortgangskaart"
    },
    he: {
      default_title: "התקדמות נחיל הקהילה SwarmCNS",
      loading: "טוען התקדמות ציבורית...",
      waiting: "ממתין ל-public-status.json...",
      invalid_src: "כתובת מקור לא חוקית (מותרים רק נתיבים יחסיים או כתובות https:// בלבד).",
      load_error: "לא ניתן לטעון סטטוס ציבורי: {err}",
      progress_sub: "{done}/{total} כרטיסים הושלמו ({pct}%)",
      subway: "מפת מטרו",
      grid: "רשת השלמה",
      gantt: "ציר זמן גאנט",
      status: "סטטוס",
      actor: "מבצע",
      apply: "הצטרפות לנחיל",
      epics: "אפיקים",
      in_progress: "בביצוע",
      ready: "מוכן",
      blocked: "חסום",
      lean_sorrys: "Lean sorrys",
      experiments: "ניסויים",
      unassigned: "לא משויך",
      status_lbl: "סטטוס",
      stage_lbl: "שלב",
      actor_lbl: "מבצע",
      aria_subway: "מפת מטרו התקדמות SwarmCNS"
    }
  };

  function normalizeWidgetLocale(raw) {
    var s = String(raw == null ? "" : raw).trim().replace(/_/g, "-").toLowerCase();
    if (!s) return "";
    if (s.indexOf("zh") === 0) {
      if (/(?:^|-)(?:tw|hk|mo|hant)(?:-|$)/.test(s)) return "zh-TW";
      return "zh";
    }
    var base = s.split("-")[0];
    if (base === "iw") base = "he";
    else if (base === "in") base = "hi";
    return VALID_LOCALES.indexOf(base) !== -1 ? base : "";
  }

  function normalizeLocale(raw) {
    return normalizeWidgetLocale(raw) || "en";
  }

  function detectWidgetLocale() {
    if (typeof navigator !== "undefined") {
      var list = Array.isArray(navigator.languages) && navigator.languages.length ? navigator.languages : [navigator.language];
      for (var i = 0; i < list.length; i += 1) {
        var found = normalizeWidgetLocale(list[i]);
        if (found) return found;
      }
    }
    return "en";
  }

  function isRtlLocale(code) {
    return Boolean(RTL_LOCALES[normalizeLocale(code)]);
  }

  function wt(locale, key, vars) {
    var norm = normalizeLocale(locale);
    var cat = WIDGET_I18N[norm] || WIDGET_I18N.en;
    var raw = cat[key] != null ? cat[key] : (WIDGET_I18N.en[key] != null ? WIDGET_I18N.en[key] : key);
    if (!vars || typeof vars !== "object") return String(raw);
    return String(raw).replace(/\{([A-Za-z0-9_]+)\}/g, function (full, k) {
      return Object.prototype.hasOwnProperty.call(vars, k) && vars[k] != null ? String(vars[k]) : full;
    });
  }

  var STATUS_PALETTE = {
    done: "#10b981",
    in_progress: "#3b82f6",
    claimed: "#0284c7",
    ready: "#6366f1",
    todo: "#64748b",
    waiting_deps: "#94a3b8",
    blocked: "#ef4444",
    held: "#f59e0b",
    deferred: "#8b5cf6",
    moved: "#64748b",
    dropped: "#475569"
  };

  var ACTOR_PALETTE = [
    "#2563eb", "#059669", "#d97706", "#7c3aed",
    "#db2777", "#0891b2", "#65a30d", "#ea580c"
  ];

  function normalizeChoice(value, allowed, fallback) {
    var v = String(value == null ? "" : value).trim().toLowerCase();
    return allowed.indexOf(v) !== -1 ? v : fallback;
  }

  function normalizeMode(value) {
    return normalizeChoice(value, VALID_MODES, "subway");
  }

  function normalizeColor(value) {
    return normalizeChoice(value, VALID_COLORS, "status");
  }

  function normalizeTheme(value) {
    return normalizeChoice(value, VALID_THEMES, "auto");
  }

  function validateApplyUrl(rawUrl) {
    var raw = String(rawUrl == null ? "" : rawUrl).trim();
    if (!raw || raw.length > 2048) {
      return null;
    }
    if (/[\x00-\x1f\x7f]/.test(raw)) {
      return null;
    }
    try {
      var parsed = new URL(raw);
      if (parsed.protocol !== "https:") {
        return null;
      }
      if (!parsed.hostname) {
        return null;
      }
      if (parsed.username || parsed.password) {
        return null;
      }
      return parsed.href;
    } catch (_err) {
      return null;
    }
  }

  function validateStatusUrl(rawUrl) {
    var raw = String(rawUrl == null ? "" : rawUrl).trim();
    if (!raw) {
      return "./public-status.json";
    }
    if (raw.length > 2048 || /[\x00-\x1f\x7f]/.test(raw)) {
      return null;
    }
    if (/^[a-zA-Z][a-zA-Z0-9+.-]*:/.test(raw) || raw.indexOf("//") === 0) {
      return validateApplyUrl(raw);
    }
    return raw;
  }

  function hashColorIndex(label) {
    var str = String(label || "unassigned");
    var h = 2166136261;
    for (var i = 0; i < str.length; i += 1) {
      h ^= str.charCodeAt(i);
      h = (h * 16777619) >>> 0;
    }
    return h % ACTOR_PALETTE.length;
  }

  function nodeFillColor(node, colorMode) {
    if (colorMode === "actor") {
      var actor = String((node && node.actor) || "").trim();
      if (!actor) {
        return "#94a3b8";
      }
      return ACTOR_PALETTE[hashColorIndex(actor)];
    }
    var eff = String((node && (node.effective_status || node.status)) || "todo").toLowerCase();
    return STATUS_PALETTE[eff] || STATUS_PALETTE[String((node && node.status) || "todo").toLowerCase()] || "#64748b";
  }

  function computeSubwayLayout(progressMap) {
    var nodes = Array.isArray(progressMap && progressMap.nodes) ? progressMap.nodes : [];
    var edges = Array.isArray(progressMap && progressMap.edges) ? progressMap.edges : [];

    var epicOrder = [];
    var epicBuckets = Object.create(null);
    for (var i = 0; i < nodes.length; i += 1) {
      var n = nodes[i];
      if (!n || !n.uid) {
        continue;
      }
      var epId = String(n.epic_id || "EPIC");
      if (!epicBuckets[epId]) {
        epicBuckets[epId] = [];
        epicOrder.push(epId);
      }
      epicBuckets[epId].push(n);
    }

    var rowStartY = 46;
    var rowStepY = 74;
    var colStartX = 160;
    var colStepX = 136;
    var maxDepth = 0;

    var placed = [];
    var byUid = Object.create(null);
    var lanes = [];

    for (var r = 0; r < epicOrder.length; r += 1) {
      var ep = epicOrder[r];
      var list = epicBuckets[ep].slice().sort(function (a, b) {
        var da = Number(a.depth || 0);
        var db = Number(b.depth || 0);
        if (da !== db) {
          return da - db;
        }
        return String(a.id || "").localeCompare(String(b.id || ""));
      });

      var depthStack = Object.create(null);
      var laneColor = ACTOR_PALETTE[r % ACTOR_PALETTE.length];
      var yBase = rowStartY + r * rowStepY;
      lanes.push({ epic_id: ep, y: yBase, color: laneColor, count: list.length });

      for (var j = 0; j < list.length; j += 1) {
        var item = list[j];
        var d = Math.max(0, Number(item.depth || 0));
        if (d > maxDepth) {
          maxDepth = d;
        }
        var stackIdx = depthStack[d] || 0;
        depthStack[d] = stackIdx + 1;
        var x = colStartX + d * colStepX + stackIdx * 34;
        var y = yBase + (stackIdx % 2 === 0 ? 0 : 16);
        var pNode = {
          uid: item.uid,
          id: item.id || item.uid,
          epic_id: ep,
          title: item.title || item.id || "",
          status: item.status || "todo",
          effective_status: item.effective_status || item.status || "todo",
          stage: item.stage || "",
          actor: item.actor || "",
          depth: d,
          critical_path: Boolean(item.critical_path),
          x: x,
          y: y
        };
        placed.push(pNode);
        byUid[pNode.uid] = pNode;
      }
    }

    var placedEdges = [];
    for (var e = 0; e < edges.length; e += 1) {
      var edge = edges[e];
      if (!edge) {
        continue;
      }
      var fromNode = byUid[edge.to];
      var toNode = byUid[edge.from];
      if (fromNode && toNode) {
        placedEdges.push({
          from: fromNode,
          to: toNode,
          rel: edge.rel || "depends_on",
          cross_epic: Boolean(edge.cross_epic)
        });
      }
    }

    var maxX = colStartX + (maxDepth + 1) * colStepX + 80;
    for (var k = 0; k < placed.length; k += 1) {
      if (placed[k].x + 120 > maxX) {
        maxX = placed[k].x + 120;
      }
    }
    var height = Math.max(150, rowStartY + Math.max(1, epicOrder.length) * rowStepY + 28);

    return {
      width: Math.max(560, maxX),
      height: height,
      lanes: lanes,
      nodes: placed,
      edges: placedEdges
    };
  }

  function computeGanttLayout(progressMap) {
    var nodes = Array.isArray(progressMap && progressMap.nodes) ? progressMap.nodes : [];
    var sorted = nodes.slice().sort(function (a, b) {
      var ea = String(a.epic_id || "");
      var eb = String(b.epic_id || "");
      if (ea !== eb) {
        return ea.localeCompare(eb);
      }
      var da = Number(a.depth || 0);
      var db = Number(b.depth || 0);
      if (da !== db) {
        return da - db;
      }
      return String(a.id || "").localeCompare(String(b.id || ""));
    });
    var maxDepth = 0;
    for (var i = 0; i < sorted.length; i += 1) {
      var d = Math.max(0, Number(sorted[i].depth || 0));
      if (d > maxDepth) {
        maxDepth = d;
      }
    }
    return {
      rows: sorted,
      totalSlots: maxDepth + 2
    };
  }

  var EosProgressWidget = {
    VALID_MODES: VALID_MODES,
    VALID_COLORS: VALID_COLORS,
    VALID_THEMES: VALID_THEMES,
    VALID_LOCALES: VALID_LOCALES,
    validateApplyUrl: validateApplyUrl,
    validateStatusUrl: validateStatusUrl,
    normalizeMode: normalizeMode,
    normalizeColor: normalizeColor,
    normalizeTheme: normalizeTheme,
    normalizeLocale: normalizeLocale,
    isRtlLocale: isRtlLocale,
    wt: wt,
    nodeFillColor: nodeFillColor,
    computeSubwayLayout: computeSubwayLayout,
    computeGanttLayout: computeGanttLayout
  };

  rootScope.EosProgressWidget = EosProgressWidget;
  if (typeof module !== "undefined" && module.exports) {
    module.exports = EosProgressWidget;
  }

  if (typeof HTMLElement === "undefined" || typeof customElements === "undefined" || typeof document === "undefined") {
    return;
  }

  function el(tag, className, textValue) {
    var node = document.createElement(tag);
    if (className) {
      node.className = className;
    }
    if (textValue !== undefined && textValue !== null) {
      node.textContent = String(textValue);
    }
    return node;
  }

  function svgEl(tag, attrs) {
    var node = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      var keys = Object.keys(attrs);
      for (var i = 0; i < keys.length; i += 1) {
        node.setAttribute(keys[i], String(attrs[keys[i]]));
      }
    }
    return node;
  }

  function buildStylesheet() {
    var style = document.createElement("style");
    style.textContent = [
      ":host {",
      "  display: block;",
      "  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Inter, Roboto, sans-serif;",
      "  --bg: #ffffff;",
      "  --bg-subtle: #f1f5f9;",
      "  --bg-card: #f8fafc;",
      "  --text: #0f172a;",
      "  --muted: #64748b;",
      "  --border: #cbd5e1;",
      "  --accent: #2563eb;",
      "  --accent-text: #ffffff;",
      "  color: var(--text);",
      "}",
      ":host([theme='dark']) {",
      "  --bg: #0f172a;",
      "  --bg-subtle: #1e293b;",
      "  --bg-card: #162033;",
      "  --text: #f1f5f9;",
      "  --muted: #94a3b8;",
      "  --border: #334155;",
      "  --accent: #3b82f6;",
      "  --accent-text: #ffffff;",
      "}",
      "@media (prefers-color-scheme: dark) {",
      "  :host(:not([theme='light'])) {",
      "    --bg: #0f172a;",
      "    --bg-subtle: #1e293b;",
      "    --bg-card: #162033;",
      "    --text: #f1f5f9;",
      "    --muted: #94a3b8;",
      "    --border: #334155;",
      "    --accent: #3b82f6;",
      "    --accent-text: #ffffff;",
      "  }",
      "}",
      ".eos-shell { background: var(--bg); border: 1px solid var(--border); border-radius: 12px; padding: 16px; box-sizing: border-box; }",
      ".eos-shell[dir='rtl'] .eos-svg { direction: ltr; }",
      ".eos-shell[dir='rtl'] .eos-gantt-track { direction: ltr; }",
      ".eos-header { display: flex; flex-wrap: wrap; gap: 12px; justify-content: space-between; align-items: center; margin-bottom: 14px; }",
      ".eos-title-wrap { display: flex; flex-direction: column; gap: 4px; }",
      ".eos-title { font-size: 16px; font-weight: 700; margin: 0; color: var(--text); }",
      ".eos-subtitle { font-size: 12px; color: var(--muted); display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }",
      ".eos-controls { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }",
      ".eos-btn-group { display: inline-flex; border: 1px solid var(--border); border-radius: 8px; overflow: hidden; }",
      ".eos-btn { border: 0; background: var(--bg-subtle); color: var(--text); font-size: 12px; font-weight: 600; padding: 6px 10px; cursor: pointer; }",
      ".eos-btn[aria-pressed='true'] { background: var(--accent); color: var(--accent-text); }",
      ".eos-apply-cta { display: inline-flex; align-items: center; gap: 6px; padding: 7px 14px; border-radius: 8px; background: var(--accent); color: var(--accent-text); text-decoration: none; font-size: 12px; font-weight: 700; }",
      ".eos-apply-cta:hover { opacity: 0.92; }",
      ".eos-badges { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 12px; }",
      ".eos-badge { background: var(--bg-subtle); border: 1px solid var(--border); border-radius: 999px; padding: 3px 10px; font-size: 11px; color: var(--text); }",
      ".eos-canvas-wrap { border: 1px solid var(--border); border-radius: 10px; background: var(--bg-card); overflow: auto; padding: 10px; }",
      ".eos-svg { display: block; width: 100%; height: auto; min-height: 150px; }",
      ".eos-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 10px; }",
      ".eos-epic-card { border: 1px solid var(--border); border-radius: 10px; padding: 10px; background: var(--bg); }",
      ".eos-epic-head { display: flex; justify-content: space-between; align-items: baseline; gap: 6px; margin-bottom: 6px; font-size: 13px; font-weight: 700; }",
      ".eos-bar-track { height: 6px; background: var(--bg-subtle); border-radius: 999px; overflow: hidden; margin-bottom: 8px; }",
      ".eos-bar-fill { height: 100%; background: #10b981; border-radius: 999px; }",
      ".eos-tile-list { display: flex; flex-wrap: wrap; gap: 5px; }",
      ".eos-tile { border: 0; border-radius: 6px; padding: 4px 7px; font-size: 11px; font-weight: 600; color: #ffffff; cursor: pointer; }",
      ".eos-gantt { display: flex; flex-direction: column; gap: 6px; min-width: 480px; }",
      ".eos-gantt-row { display: grid; grid-template-columns: 160px 1fr; gap: 10px; align-items: center; font-size: 12px; }",
      ".eos-gantt-label { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; color: var(--text); font-weight: 600; }",
      ".eos-gantt-track { position: relative; height: 22px; background: var(--bg-subtle); border-radius: 6px; }",
      ".eos-gantt-bar { position: absolute; top: 3px; height: 16px; border-radius: 4px; color: #ffffff; font-size: 10px; font-weight: 700; display: flex; align-items: center; padding: 0 6px; cursor: pointer; box-sizing: border-box; overflow: hidden; white-space: nowrap; }",
      ".eos-inspector { margin-top: 10px; padding: 10px 12px; border-radius: 8px; background: var(--bg-subtle); border: 1px solid var(--border); font-size: 12px; color: var(--text); }",
      ".eos-modules { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 10px; margin-top: 12px; }",
      ".eos-module-box { border: 1px solid var(--border); border-radius: 8px; padding: 10px; background: var(--bg-card); font-size: 12px; }",
      ".eos-error { padding: 14px; border-radius: 8px; border: 1px solid #ef4444; color: #ef4444; font-size: 13px; }"
    ].join("\n");
    return style;
  }

  class EosProgressMapElement extends HTMLElement {
    static get observedAttributes() {
      return ["src", "mode", "color", "theme", "apply-url", "locale"];
    }

    constructor() {
      super();
      this._shadow = this.attachShadow({ mode: "open" });
      this._data = null;
      this._error = "";
      this._errorKey = "";
      this._errorVars = null;
      this._selectedNode = null;
      this._mode = "subway";
      this._color = "status";
      this._locale = detectWidgetLocale();
      this._loadedSrc = "";
    }

    connectedCallback() {
      this._mode = normalizeMode(this.getAttribute("mode"));
      this._color = normalizeColor(this.getAttribute("color"));
      var rawLoc = this.getAttribute("locale");
      this._locale = rawLoc ? normalizeLocale(rawLoc) : detectWidgetLocale();
      this.render();
      this._loadIfNeeded();
    }

    attributeChangedCallback(name, _oldVal, newVal) {
      if (name === "mode") {
        this._mode = normalizeMode(newVal);
      } else if (name === "color") {
        this._color = normalizeColor(newVal);
      } else if (name === "locale") {
        this._locale = newVal ? normalizeLocale(newVal) : detectWidgetLocale();
      } else if (name === "src") {
        this._loadedSrc = "";
        if (this.isConnected) {
          this._loadIfNeeded();
        }
      }
      if (this.isConnected) {
        this.render();
      }
    }

    setData(payload) {
      this._data = payload && typeof payload === "object" ? payload : null;
      this._error = "";
      this._errorKey = "";
      this._errorVars = null;
      this._selectedNode = null;
      this.render();
    }

    _loadIfNeeded() {
      var rawSrc = this.getAttribute("src");
      if (!rawSrc && this._data) {
        return;
      }
      var safeSrc = validateStatusUrl(rawSrc || "./public-status.json");
      if (!safeSrc) {
        this._errorKey = "invalid_src";
        this._errorVars = null;
        this._error = wt(this._locale, "invalid_src");
        this.render();
        return;
      }
      if (safeSrc === this._loadedSrc && this._data) {
        return;
      }
      this._loadedSrc = safeSrc;
      var self = this;
      if (typeof fetch !== "function") {
        return;
      }
      fetch(safeSrc, { credentials: "omit", cache: "no-store" })
        .then(function (resp) {
          if (!resp.ok) {
            throw new Error("HTTP " + resp.status);
          }
          return resp.json();
        })
        .then(function (jsonData) {
          self._data = jsonData;
          self._error = "";
          self._errorKey = "";
          self._errorVars = null;
          self.render();
        })
        .catch(function (err) {
          var errMsg = err && err.message ? err.message : String(err);
          self._errorKey = "load_error";
          self._errorVars = { err: errMsg };
          self._error = wt(self._locale, "load_error", self._errorVars);
          self.render();
        });
    }

    _renderSubway(container, data) {
      var layout = computeSubwayLayout(data.progress_map || { nodes: [], edges: [] });
      var svg = svgEl("svg", {
        viewBox: "0 0 " + layout.width + " " + layout.height,
        class: "eos-svg",
        role: "img",
        "aria-label": wt(this._locale, "aria_subway")
      });

      for (var l = 0; l < layout.lanes.length; l += 1) {
        var lane = layout.lanes[l];
        svg.appendChild(svgEl("line", {
          x1: 140,
          y1: lane.y,
          x2: layout.width - 24,
          y2: lane.y,
          stroke: lane.color,
          "stroke-width": 4,
          "stroke-opacity": 0.28,
          "stroke-linecap": "round"
        }));
        var lbl = svgEl("text", {
          x: 10,
          y: lane.y + 4,
          fill: "currentColor",
          "font-size": 12,
          "font-weight": 700
        });
        lbl.textContent = lane.epic_id;
        svg.appendChild(lbl);
      }

      for (var e = 0; e < layout.edges.length; e += 1) {
        var ed = layout.edges[e];
        var mx = Math.round((ed.from.x + ed.to.x) / 2);
        var dAttr = "M " + ed.from.x + " " + ed.from.y + " C " + mx + " " + ed.from.y + ", " + mx + " " + ed.to.y + ", " + ed.to.x + " " + ed.to.y;
        svg.appendChild(svgEl("path", {
          d: dAttr,
          fill: "none",
          stroke: ed.cross_epic ? "#f59e0b" : "#94a3b8",
          "stroke-width": ed.cross_epic ? 1.25 : 1.75,
          "stroke-dasharray": ed.cross_epic ? "4 3" : "none",
          "stroke-opacity": ed.cross_epic ? 0.30 : 0.65
        }));
      }

      var self = this;
      for (var n = 0; n < layout.nodes.length; n += 1) {
        (function (node) {
          var g = svgEl("g", { style: "cursor:pointer" });
          var fill = nodeFillColor(node, self._color);
          var ring = svgEl("circle", {
            cx: node.x,
            cy: node.y,
            r: node.critical_path ? 11 : 9,
            fill: fill,
            stroke: "#ffffff",
            "stroke-width": 2.5
          });
          var text = svgEl("text", {
            x: node.x,
            y: node.y - 14,
            "text-anchor": "middle",
            fill: "currentColor",
            "font-size": 10,
            "font-weight": 600
          });
          text.textContent = node.id;
          g.appendChild(ring);
          g.appendChild(text);
          g.addEventListener("click", function () {
            self._selectedNode = node;
            self.render();
          });
          svg.appendChild(g);
        })(layout.nodes[n]);
      }

      container.appendChild(svg);
    }

    _renderGrid(container, data) {
      var grid = el("div", "eos-grid");
      var epics = Array.isArray(data.epics) ? data.epics : [];
      var cards = Array.isArray(data.cards) ? data.cards : [];
      var byEpic = Object.create(null);
      for (var i = 0; i < cards.length; i += 1) {
        var c = cards[i];
        var ep = String(c.epic_id || "EPIC");
        if (!byEpic[ep]) {
          byEpic[ep] = [];
        }
        byEpic[ep].push(c);
      }

      var self = this;
      for (var j = 0; j < epics.length; j += 1) {
        var epic = epics[j];
        var box = el("div", "eos-epic-card");
        var head = el("div", "eos-epic-head");
        head.appendChild(el("span", "", epic.id + (epic.title ? " — " + epic.title : "")));
        var pct = Number(epic.completion_pct || 0);
        head.appendChild(el("span", "", pct.toFixed(0) + "%"));
        box.appendChild(head);

        var track = el("div", "eos-bar-track");
        var fillBar = el("div", "eos-bar-fill");
        fillBar.style.width = Math.max(0, Math.min(100, pct)) + "%";
        track.appendChild(fillBar);
        box.appendChild(track);

        var tiles = el("div", "eos-tile-list");
        var epCards = byEpic[epic.id] || [];
        for (var k = 0; k < epCards.length; k += 1) {
          (function (card) {
            var btn = el("button", "eos-tile", card.id);
            btn.type = "button";
            btn.style.backgroundColor = nodeFillColor(card, self._color);
            btn.title = card.title + " (" + (card.effective_status || card.status) + ")";
            btn.addEventListener("click", function () {
              self._selectedNode = card;
              self.render();
            });
            tiles.appendChild(btn);
          })(epCards[k]);
        }
        box.appendChild(tiles);
        grid.appendChild(box);
      }
      container.appendChild(grid);
    }

    _renderGantt(container, data) {
      var layout = computeGanttLayout(data.progress_map || { nodes: [] });
      var wrap = el("div", "eos-gantt");
      var self = this;
      for (var i = 0; i < layout.rows.length; i += 1) {
        (function (node) {
          var row = el("div", "eos-gantt-row");
          row.appendChild(el("div", "eos-gantt-label", node.epic_id + "/" + node.id));
          var track = el("div", "eos-gantt-track");
          var depth = Math.max(0, Number(node.depth || 0));
          var leftPct = (depth / layout.totalSlots) * 100;
          var widthPct = Math.max(12, (1 / layout.totalSlots) * 100);
          var bar = el("div", "eos-gantt-bar", node.title || node.id);
          bar.style.left = leftPct.toFixed(2) + "%";
          bar.style.width = Math.min(100 - leftPct, widthPct).toFixed(2) + "%";
          bar.style.backgroundColor = nodeFillColor(node, self._color);
          bar.addEventListener("click", function () {
            self._selectedNode = node;
            self.render();
          });
          track.appendChild(bar);
          row.appendChild(track);
          wrap.appendChild(row);
        })(layout.rows[i]);
      }
      container.appendChild(wrap);
    }

    render() {
      var shadow = this._shadow;
      while (shadow.firstChild) {
        shadow.removeChild(shadow.firstChild);
      }
      shadow.appendChild(buildStylesheet());

      var loc = this._locale || "en";
      var rtl = isRtlLocale(loc);
      this.setAttribute("dir", rtl ? "rtl" : "ltr");
      var shell = el("section", "eos-shell");
      shell.setAttribute("dir", rtl ? "rtl" : "ltr");
      shell.setAttribute("lang", loc);
      var header = el("div", "eos-header");
      var titleWrap = el("div", "eos-title-wrap");
      var proj = (this._data && this._data.project) || {};
      var vel = (this._data && this._data.velocity) || {};
      titleWrap.appendChild(el("h2", "eos-title", proj.title || wt(loc, "default_title")));
      var subText = this._data
        ? wt(loc, "progress_sub", {
            done: vel.done || 0,
            total: vel.total_cards || 0,
            pct: Number(vel.completion_pct || 0).toFixed(1)
          })
        : wt(loc, "loading");
      titleWrap.appendChild(el("div", "eos-subtitle", subText));
      header.appendChild(titleWrap);

      var controls = el("div", "eos-controls");
      var modeGroup = el("div", "eos-btn-group");
      var self = this;
      var modeLabels = {
        subway: wt(loc, "subway"),
        grid: wt(loc, "grid"),
        gantt: wt(loc, "gantt")
      };
      for (var m = 0; m < VALID_MODES.length; m += 1) {
        (function (mKey) {
          var b = el("button", "eos-btn", modeLabels[mKey]);
          b.type = "button";
          b.setAttribute("aria-pressed", String(self._mode === mKey));
          b.addEventListener("click", function () {
            self._mode = mKey;
            self.render();
          });
          modeGroup.appendChild(b);
        })(VALID_MODES[m]);
      }
      controls.appendChild(modeGroup);

      var colorGroup = el("div", "eos-btn-group");
      var colorLabels = {
        status: wt(loc, "status"),
        actor: wt(loc, "actor")
      };
      for (var c = 0; c < VALID_COLORS.length; c += 1) {
        (function (cKey) {
          var b = el("button", "eos-btn", colorLabels[cKey]);
          b.type = "button";
          b.setAttribute("aria-pressed", String(self._color === cKey));
          b.addEventListener("click", function () {
            self._color = cKey;
            self.render();
          });
          colorGroup.appendChild(b);
        })(VALID_COLORS[c]);
      }
      controls.appendChild(colorGroup);

      var validApply = validateApplyUrl(this.getAttribute("apply-url"));
      if (validApply) {
        var cta = el("a", "eos-apply-cta", wt(loc, "apply"));
        cta.href = validApply;
        cta.target = "_blank";
        cta.rel = "noopener noreferrer";
        controls.appendChild(cta);
      }

      header.appendChild(controls);
      shell.appendChild(header);

      if (this._error || this._errorKey) {
        var errTxt = this._errorKey ? wt(loc, this._errorKey, this._errorVars) : this._error;
        shell.appendChild(el("div", "eos-error", errTxt));
        shadow.appendChild(shell);
        return;
      }

      if (!this._data) {
        shell.appendChild(el("div", "eos-canvas-wrap", wt(loc, "waiting")));
        shadow.appendChild(shell);
        return;
      }

      var badges = el("div", "eos-badges");
      badges.appendChild(el("span", "eos-badge", wt(loc, "epics") + ": " + (vel.epics_done || 0) + "/" + (vel.epics_total || 0)));
      badges.appendChild(el("span", "eos-badge", wt(loc, "in_progress") + ": " + (vel.in_progress || 0)));
      badges.appendChild(el("span", "eos-badge", wt(loc, "ready") + ": " + (vel.ready || 0)));
      badges.appendChild(el("span", "eos-badge", wt(loc, "blocked") + ": " + (vel.blocked || 0)));
      if (this._data.lean_sorry_burndown && this._data.lean_sorry_burndown.available) {
        badges.appendChild(el("span", "eos-badge", wt(loc, "lean_sorrys") + ": " + (this._data.lean_sorry_burndown.total_sorrys || 0)));
      }
      if (this._data.experiment_leaderboard && this._data.experiment_leaderboard.available) {
        var entries = this._data.experiment_leaderboard.entries || [];
        badges.appendChild(el("span", "eos-badge", wt(loc, "experiments") + ": " + entries.length));
      }
      shell.appendChild(badges);

      var canvasWrap = el("div", "eos-canvas-wrap");
      if (this._mode === "grid") {
        this._renderGrid(canvasWrap, this._data);
      } else if (this._mode === "gantt") {
        this._renderGantt(canvasWrap, this._data);
      } else {
        this._renderSubway(canvasWrap, this._data);
      }
      shell.appendChild(canvasWrap);

      if (this._selectedNode) {
        var sn = this._selectedNode;
        var summary = [
          sn.uid || (sn.epic_id + "/" + sn.id),
          sn.title || "",
          wt(loc, "status_lbl") + "=" + (sn.effective_status || sn.status || ""),
          sn.stage ? wt(loc, "stage_lbl") + "=" + sn.stage : "",
          sn.actor ? wt(loc, "actor_lbl") + "=" + sn.actor : wt(loc, "unassigned")
        ].filter(Boolean).join(" | ");
        shell.appendChild(el("div", "eos-inspector", summary));
      }

      shadow.appendChild(shell);
    }
  }

  if (!customElements.get("cns-progress-map")) {
    customElements.define("cns-progress-map", EosProgressMapElement);
  }
})(typeof globalThis !== "undefined" ? globalThis : window);
