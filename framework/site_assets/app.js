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

  const state = {
    tab: "overview",
    globalQuery: "",
    kanbanMode: "stream", // "stream" | "status"
    kanbanStream: "all",
    kanbanEpic: "all",
    kanbanTag: "all",
    kanbanQuickFilter: "all", // "all" | "open" | "claimed" | "ready" | "bugs" | "blocked"
    kanbanHideDone: false,
    kanbanCompact: false,
    selectedEpicId: null,
    selectedSpecKey: "master",
    epicSort: "newest", // "newest" | "oldest" | "num_desc" | "num_asc" | "active"
    dagEpic: null,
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
    pendingProposals: new Map(),
    activeInspectorUid: null,
    activeInspectorForm: null, // "follow_on" | "inbox" | "hold" | "answer" | "ledger" | null
    boardKindFilter: "all", // "all" | "handoff" | "qa" | "proposal" | "debug" | "warning" | "request" | "note" | "reservation"
    boardReplyTo: "",
    boardComposeTo: "@all",
    boardComposeKind: "note",
    boardDraftMessage: "",
    boardArchiveSelected: "", // "" = active board | "board-NNN" = viewing archive
    boardArchiveData: null,
    boardSearchQuery: "",
    boardSearchHits: null,
    epicQueueRevs: {},
    autoRefresh: (() => {
      try {
        return localStorage.getItem("eos-auto-refresh") !== "0";
      } catch (e) {
        return true;
      }
    })(),
  };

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
    if (!md) return '<p class="empty-state">No content.</p>';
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
    node.innerHTML = `<span style="flex:1">${esc(message)}</span><span style="display:flex;gap:6px;align-items:center;flex-shrink:0">${actionHtml}<button type="button" class="btn btn-sm toast-close-btn" aria-label="Dismiss">×</button></span>`;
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
      claimed: "Claimed",
      held: "On Hold",
      ready: "Ready",
      waiting_deps: "Waiting Deps",
      in_progress: "Claimed",
      blocked: "Blocked",
      done: "Done",
      deferred: "Deferred",
      moved: "Moved",
      dropped: "Dropped",
      todo: "Todo",
      active: "Active",
    };
    return map[st] || st || "Open";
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
    return (SNAP.items || []).find((it) => it.uid === uid) || null;
  }

  function decisionByUid(uid) {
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
    return String(a || "").localeCompare(String(b || ""), undefined, { numeric: true, sensitivity: "base" });
  }

  function epicNumOf(obj) {
    if (!obj) return 0;
    if (typeof obj.epic_num === "number" && obj.epic_num > 0) return obj.epic_num;
    const src = `${obj.epic_id || ""} ${obj.id || ""} ${obj.rel_path || ""} ${obj.label || ""}`;
    const m = src.match(/EPIC_(\d+)/i);
    return m ? parseInt(m[1], 10) : 0;
  }

  function compareDates(daRaw, dbRaw, dir, tieA, tieB) {
    const da = String(daRaw || "").trim();
    const db = String(dbRaw || "").trim();
    const hasA = Boolean(da);
    const hasB = Boolean(db);
    // Undated entries always sink to the bottom in both newest and oldest views.
    if (hasA !== hasB) return hasA ? -1 : 1;
    if (hasA && hasB && da !== db) {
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

  function formatTimestamp(ts) {
    const s = String(ts || "").trim();
    if (!s) return "";
    if (s.endsWith(" 00:00")) return s.slice(0, 10);
    return s.slice(0, 16);
  }

  function getSortedEpics(list, mode) {
    const healthRank = { attention: 0, active: 1, todo: 2, deferred: 3, complete: 4 };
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
    const label = depIds.length === 1 ? `Elevate ${depIds[0]} too` : `Elevate ${depIds.length} prereqs too`;
    const detail =
      blockedDeps.length === 1
        ? `${first.card_id} depends on open ${first.dep_id}${first.dep_title ? ` (${first.dep_title})` : ""} placed below it.`
        : `${first.card_id} has ${blockedDeps.length} open prerequisite(s) placed below it (${depIds.join(", ")}).`;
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
    if (data && data.snapshot) {
      SNAP = data.snapshot;
      syncQueueRevsFromSnapshot(SNAP);
      updateHeader();
      renderActiveTab();
    } else if (LIVE_API) {
      await refreshSnapshot(true);
    }
    if (result && result.queue_rev && targetEpic) {
      state.epicQueueRevs[targetEpic] = result.queue_rev;
    }
    showToast((result && result.message) || "Updated EOS state.", "ok");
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
      showToast("Read-only mode: restart with `eos/epic.py site serve --writable` to apply changes.", "warn");
      return null;
    }
    const endpoint = RUNTIME.reorder_api || "/api/card/reorder";
    try {
      const res = await fetch(endpoint, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-EOS-CSRF": RUNTIME.csrf_token || "",
        },
        body: JSON.stringify(payload),
      });
      if (res.status === 404 && RUNTIME.action_api) {
        return await executeControlAction("reorder_cards", payload);
      }
      const data = await res.json();
      if (!res.ok) {
        if (res.status === 409 && data.error === "queue_rev_conflict") {
          showToast(data.message || "Queue order changed concurrently — refreshed live board.", "warn");
          if (data.snapshot) {
            SNAP = data.snapshot;
            syncQueueRevsFromSnapshot(SNAP);
            updateHeader();
            renderActiveTab();
          } else {
            await refreshSnapshot(true);
          }
        } else if (res.status === 409 && data.error === "card_claimed_by_agent") {
          showToast(data.message || "Card is claimed by an active agent and cannot be modified mid-flight.", "warn");
        } else {
          showToast(data.message || data.error || "Reorder failed.", "error");
        }
        return null;
      }
      return await _applyControlResponse(data, payload && payload.epic_id);
    } catch (err) {
      showToast("Failed to reach local EOS server.", "error");
      return null;
    }
  }

  async function quickAddCardRequest(payload) {
    if (!RUNTIME.writable) {
      showToast("Read-only mode: restart with `eos/epic.py site serve --writable` to apply changes.", "warn");
      return null;
    }
    const endpoint = RUNTIME.quick_add_api || "/api/card/quick-add";
    try {
      const res = await fetch(endpoint, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-EOS-CSRF": RUNTIME.csrf_token || "",
        },
        body: JSON.stringify(payload),
      });
      if (res.status === 404 && RUNTIME.action_api) {
        return await executeControlAction("quick_capture_card", payload);
      }
      const data = await res.json();
      if (!res.ok) {
        showToast(data.message || data.error || "Quick Add failed.", "error");
        return null;
      }
      return await _applyControlResponse(data, payload && payload.epic_id);
    } catch (err) {
      showToast("Failed to reach local EOS server.", "error");
      return null;
    }
  }

  async function executeControlAction(action, payload) {
    if (!RUNTIME.writable || !RUNTIME.action_api) {
      showToast("Read-only mode: restart with `eos/epic.py site serve --writable` to apply changes.", "warn");
      return null;
    }
    try {
      const res = await fetch(RUNTIME.action_api, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-EOS-CSRF": RUNTIME.csrf_token || "",
        },
        body: JSON.stringify({ action, payload }),
      });
      const data = await res.json();
      if (!res.ok) {
        if (res.status === 409 && data.error === "queue_rev_conflict") {
          showToast(data.message || "Queue order changed concurrently — refreshed live board.", "warn");
          if (data.snapshot) {
            SNAP = data.snapshot;
            syncQueueRevsFromSnapshot(SNAP);
            updateHeader();
            renderActiveTab();
          } else {
            await refreshSnapshot(true);
          }
        } else if (res.status === 409 && data.error === "card_claimed_by_agent") {
          showToast(data.message || "Card is claimed by an active agent and cannot be modified mid-flight.", "warn");
        } else {
          showToast(data.message || data.error || "Action failed.", "error");
        }
        return null;
      }
      return await _applyControlResponse(data, payload && payload.epic_id);
    } catch (err) {
      showToast("Failed to reach local EOS server.", "error");
      return null;
    }
  }

  // --- Theme toggle ---
  function applyTheme(mode, persist) {
    const meta = document.querySelector('meta[name="color-scheme"]');
    if (mode === "light" || mode === "dark") {
      meta.content = mode;
      if (persist) {
        try { localStorage.setItem("eos-color-scheme", mode); } catch (e) {}
      }
    } else {
      meta.content = "light dark";
      if (persist) {
        try { localStorage.removeItem("eos-color-scheme"); } catch (e) {}
      }
    }
    document.querySelectorAll("[data-theme]").forEach((btn) => {
      btn.setAttribute("aria-pressed", String(btn.dataset.theme === mode));
    });
  }

  function initTheme() {
    let saved = "system";
    try {
      const v = localStorage.getItem("eos-color-scheme");
      if (v === "light" || v === "dark") saved = v;
    } catch (e) {}
    applyTheme(saved, false);
    document.querySelectorAll("[data-theme]").forEach((btn) => {
      btn.addEventListener("click", () => applyTheme(btn.dataset.theme, true));
    });
    window.addEventListener("storage", (ev) => {
      if (ev.key === "eos-color-scheme") {
        applyTheme(ev.newValue === "light" || ev.newValue === "dark" ? ev.newValue : "system", false);
      }
    });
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
    inspectorTitle.textContent = title || "Details";
    inspectorBadges.innerHTML = badgesHtml || "";
    inspectorBody.innerHTML = bodyHtml || "";
    if (!inspectorDialog.open) {
      inspectorDialog.showModal();
    }
    inspectorBody.scrollTop = 0;
  }

  function renderInspectorForm(it) {
    if (!state.activeInspectorForm) return "";
    if (state.activeInspectorForm === "follow_on") {
      return `<form class="inline-form" id="inspActionForm" data-form-action="add_follow_on">
        <strong>Add Follow-On Task (depends_on: <code>${esc(it.id)}</code>)</strong>
        <input name="title" type="text" required placeholder="Short imperative title for the follow-on card…">
        <textarea name="scope" placeholder="Optional scope details or acceptance criteria…"></textarea>
        <div style="display:flex;gap:8px">
          <button type="submit" class="btn btn-primary btn-sm">Create Follow-On Card</button>
          <button type="button" class="btn btn-sm" data-cancel-form>Cancel</button>
        </div>
      </form>`;
    }
    if (state.activeInspectorForm === "inbox") {
      return `<form class="inline-form" id="inspActionForm" data-form-action="queue_inbox">
        <strong>Queue Owner Inbox Directive (<code>${esc(it.epic_id)}/_eos/OWNER_INBOX.md</code>)</strong>
        <textarea name="message" required placeholder="Instruction or note for agents at the next wave/checkpoint…"></textarea>
        <div style="display:flex;gap:8px">
          <button type="submit" class="btn btn-primary btn-sm">Queue Directive</button>
          <button type="button" class="btn btn-sm" data-cancel-form>Cancel</button>
        </div>
      </form>`;
    }
    if (state.activeInspectorForm === "hold") {
      return `<form class="inline-form" id="inspActionForm" data-form-action="set_hold">
        <strong>Place Owner Hold on <code>${esc(it.id)}</code></strong>
        <input name="reason" type="text" placeholder="Why is this card paused? (excluded from epic.py ready)">
        <div style="display:flex;gap:8px">
          <button type="submit" class="btn btn-primary btn-sm">Confirm Hold</button>
          <button type="button" class="btn btn-sm" data-cancel-form>Cancel</button>
        </div>
      </form>`;
    }
    if (state.activeInspectorForm === "answer") {
      return `<form class="inline-form" id="inspActionForm" data-form-action="answer_awaiting">
        <strong>Answer Awaiting Question on <code>${esc(it.id)}</code></strong>
        ${it.question ? `<div style="font-size:12px;color:var(--text-secondary)">Question: ${esc(it.question)}</div>` : ""}
        <textarea name="answer" required placeholder="Your decision or answer…"></textarea>
        <div style="display:flex;gap:8px">
          <button type="submit" class="btn btn-primary btn-sm">Record Answer</button>
          <button type="button" class="btn btn-sm" data-cancel-form>Cancel</button>
        </div>
      </form>`;
    }
    return "";
  }

  function openItemInspector(uid) {
    const it = itemByUid(uid);
    if (!it) return;
    state.activeInspectorUid = uid;

    const badges = [
      `<span class="pill pill-mono">${esc(it.id)}</span>`,
      it.claimed
        ? `<span class="pill pill-claimed"><span class="pulse-dot"></span> Claimed · ${esc(it.claimed_by)}</span>`
        : `<span class="pill ${pillClass(it.effective_status)}">${esc(statusLabel(it.effective_status))}</span>`,
      `<span class="pill">${esc(it.stream_title)}</span>`,
    ];
    if (it.priority != null) badges.push(`<span class="pill pill-prio">P${esc(it.priority)}</span>`);
    if (it.is_bug) badges.push(bugBadgesHtml(it));
    if (it.hold) badges.push(`<span class="pill pill-held">On Hold</span>`);
    if (it.epic_id) badges.push(`<span class="pill pill-mono">${esc(it.epic_id)}</span>`);
    if (it.private) badges.push(`<span class="pill pill-private">Private</span>`);
    if (it.stale_evidence) badges.push(`<span class="pill pill-danger">Stale Evidence</span>`);

    function renderPathChip(rawPath) {
      const full = String(rawPath || "").trim();
      const parts = full.split("/");
      const base = parts.pop() || full;
      const dir = parts.length ? (parts.length > 2 ? `…/${parts.slice(-2).join("/")}/` : `${parts.join("/")}/`) : "";
      return `<button type="button" class="path-chip" data-copy-path="${esc(full)}" title="${esc(full)} (click to copy path)">` +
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
    addCell("File", renderPathChip(it.rel_path), true);
    if (it.stage) addCell("Stage", esc(it.stage));
    if (it.owner) addCell("Owner", esc(it.owner));
    if (it.claimed) addCell("Active Lock", `Claimed by ${esc(it.claimed_by)} (direct edits disabled)`);
    if (it.session_tool || it.session_id) {
      const sLbl = [it.session_tool, it.chat_title, it.session_id ? `<code>${esc(it.session_id)}</code>` : ""].filter(Boolean).join(" · ");
      addCell("Agent Session", sLbl);
    }
    if (it.priority != null) addCell("Priority", `P${esc(it.priority)}`);
    if (it.hold) addCell("Owner Hold", esc(it.hold_reason || "Paused by owner"));
    if (it.awaiting) addCell("Awaiting", `${esc(it.awaiting)}${it.question ? " — " + esc(it.question) : ""}`);
    if (it.org) addCell("Organization", esc(it.org));
    if (it.contact) addCell("Contact", esc(it.contact));
    if (it.entity_type) addCell("Entity Type", esc(it.entity_type));
    if (it.pipeline_stage) addCell("Pipeline Stage", esc(it.pipeline_stage));
    if (it.last_touch) addCell("Last Touch", esc(it.last_touch));
    if (it.next_due) addCell("Next Due", esc(it.next_due));
    if (it.moved_to) {
      addCell(
        "Moved To",
        `<button type="button" class="btn btn-sm" data-open-item="${esc(it.moved_to)}">${esc(it.moved_to)}</button>`
      );
    }
    if (it.tags && it.tags.length) {
      addCell(
        "Tags",
        `<div class="meta-chip-list">${it.tags.map((t) => `<span class="pill">${esc(t)}</span>`).join("")}</div>`,
        it.tags.length > 4
      );
    }
    if (it.depends_on && it.depends_on.length) {
      addCell(
        "Depends On",
        `<div class="meta-chip-list">${it.depends_on
          .map((d) => `<button type="button" class="btn btn-sm" data-open-item="${esc(d)}">${esc(d)}</button>`)
          .join("")}</div>`,
        it.depends_on.length > 3
      );
    }
    if (it.decisions && it.decisions.length) {
      addCell(
        "Decisions",
        `<div class="meta-chip-list">${it.decisions
          .map((d) => `<button type="button" class="btn btn-sm" data-open-decision="${esc(it.epic_id ? it.epic_id + "/" + d : d)}">${esc(d)}</button>`)
          .join("")}</div>`,
        it.decisions.length > 3
      );
    }
    if (it.specs && it.specs.length) {
      addCell(
        "Linked Specs",
        `<div class="meta-chip-list">${it.specs.map((s) => renderPathChip(s)).join("")}</div>`,
        true
      );
    }
    if (it.external_refs && it.external_refs.length) {
      addCell(
        "External Links",
        it.external_refs
          .map((u) => {
            const safe = safeUrl(u, it);
            return safe ? `<a href="${esc(safe)}" target="_blank" rel="noopener noreferrer">${esc(u)}</a>` : esc(u);
          })
          .join("<br>"),
        true
      );
    }

    let claimedBannerHtml = "";
    if (it.claimed || it.session_id || it.session_tool) {
      const toolLow = String(it.session_tool || "").toLowerCase();
      const sessionActions = [];
      if (it.session_id) {
        if (toolLow === "antigravity" || !toolLow) {
          sessionActions.push(`<button type="button" class="btn btn-sm" data-copy-text="conversation://${esc(it.session_id)}">Copy conversation:// Link</button>`);
        }
        if (toolLow === "claude-code" || toolLow === "claude") {
          sessionActions.push(`<button type="button" class="btn btn-sm" data-copy-text="claude --resume ${esc(it.session_id)}">Copy claude --resume</button>`);
        }
        if (toolLow === "codex") {
          sessionActions.push(`<button type="button" class="btn btn-sm" data-copy-text="codex resume ${esc(it.session_id)}">Copy codex resume</button>`);
        }
        sessionActions.push(`<button type="button" class="btn btn-sm" data-copy-text="${esc(it.session_id)}">Copy Session ID</button>`);
      }
      if (it.path && (toolLow === "cursor" || toolLow === "grok" || toolLow === "grok-build")) {
        const cursorUri = safeCursorFileUri(it);
        if (cursorUri) {
          sessionActions.push(`<a class="btn btn-sm" href="${esc(cursorUri)}">Open in Grok Build / Cursor</a>`);
        }
      }
      const sessHeader = it.session_id
        ? `<div style="margin-top:6px;font-size:12px">Session: <strong>${esc(it.session_tool || "agent")}</strong>${it.chat_title ? " · " + esc(it.chat_title) : ""} · <code>${esc(it.session_id)}</code></div>`
        : "";
      const transcriptShell = RUNTIME.transcript_api && it.session_id
        ? `<div id="liveTranscriptBox" style="margin-top:10px;padding-top:10px;border-top:1px solid var(--border)">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px">
              <strong style="font-size:12px">Live Agent Activity (Transcript Tail)</strong>
              <button type="button" class="btn btn-sm" id="refreshTranscriptBtn">Refresh Activity</button>
            </div>
            <div id="liveTranscriptBody" style="font-size:12px;color:var(--text-secondary)">Loading recent activity…</div>
          </div>`
        : "";
      if (it.claimed) {
        claimedBannerHtml = `<div class="claimed-banner">
          <strong>Locked — Claimed by ${esc(it.claimed_by)}</strong><br>
          This card is currently being worked on by an active agent. You cannot edit, reprioritize, or hold it mid-flight,
          but you can <strong>Add Follow-On Task</strong> (runs automatically after this finishes) or <strong>Queue an Owner Inbox Note</strong>.
          ${sessHeader}
          ${sessionActions.length ? `<div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:8px">${sessionActions.join("")}</div>` : ""}
          ${transcriptShell}
        </div>`;
      } else if (it.session_id || it.session_tool) {
        claimedBannerHtml = `<div class="panel" style="margin-bottom:14px">
          <strong>Recorded Agent Session</strong>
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
            <button type="button" class="btn btn-primary btn-sm" data-insp-form="follow_on">+ Add Follow-On Task</button>
            <button type="button" class="btn btn-sm" data-insp-form="inbox">Queue Owner Inbox Note</button>
            ${it.awaiting ? '<button type="button" class="btn btn-sm" data-insp-form="answer">Answer Question (Inbox)</button>' : ""}
          `;
        } else {
          controlButtons = `
            ${it.status === "todo" ? `<button type="button" class="btn btn-primary btn-sm" data-quick-prio="${esc(it.uid)}">Prioritize Top (P1)</button>` : ""}
            ${it.hold
              ? `<button type="button" class="btn btn-sm" data-clear-hold="${esc(it.uid)}">Clear Hold</button>`
              : `<button type="button" class="btn btn-sm" data-insp-form="hold">Hold Card</button>`}
            ${it.awaiting ? '<button type="button" class="btn btn-sm" data-insp-form="answer">Answer Question</button>' : ""}
            <button type="button" class="btn btn-sm" data-insp-form="follow_on">+ Add Follow-On</button>
            <button type="button" class="btn btn-sm" data-insp-form="inbox">Queue Owner Note</button>
          `;
        }
      } else {
        controlButtons = `<span class="pill" title="Restart with eos/epic.py site serve --writable to enable actions">Read-only mode</span>`;
      }
    }

    let warningHtml = "";
    if (it.stale_evidence && it.stale_reasons && it.stale_reasons.length) {
      warningHtml = `<div class="panel" style="border-color:var(--danger);margin-bottom:14px">
        <strong style="color:var(--danger)">Evidence Attention Required</strong>
        <ul>${it.stale_reasons.map((r) => `<li>${esc(r)}</li>`).join("")}</ul>
      </div>`;
    }

    const actionsHtml = `<div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:14px">
      ${controlButtons}
      ${it.epic_id ? `<button type="button" class="btn btn-sm" data-jump-epic="${esc(it.epic_id)}">Open Epic &amp; Specs</button>` : ""}
      ${it.item_kind === "card" ? `<button type="button" class="btn btn-sm" data-jump-dag="${esc(it.epic_id)}">View in DAG</button>` : ""}
      ${RUNTIME.writable && it.item_kind === "card" && it.epic_id ? `<button type="button" class="btn btn-sm" data-report-bug-for="${esc(it.uid)}">Report Bug</button>` : ""}
      <button type="button" class="btn btn-sm" data-copy-path="${esc(it.path)}">Copy Path</button>
    </div>`;

    const formHtml = renderInspectorForm(it);
    const bodyHtml = `${claimedBannerHtml}${actionsHtml}${formHtml}${warningHtml}<div class="meta-grid">${metaCells.join("")}</div><div class="md-body">${renderMarkdown(it.markdown, it)}</div>`;
    openInspector({ title: it.title, badgesHtml: badges.join(""), bodyHtml });

    async function loadTranscript() {
      const box = document.getElementById("liveTranscriptBody");
      if (!box || !RUNTIME.transcript_api) return;
      box.textContent = "Loading recent activity…";
      try {
        const res = await fetch(`${RUNTIME.transcript_api}?uid=${encodeURIComponent(it.uid)}&limit=12`, { cache: "no-store" });
        const data = await res.json();
        if (!res.ok || !data.available) {
          box.textContent = (data && (data.hint || data.message)) || "No live transcript available.";
          return;
        }
        if (!data.events || !data.events.length) {
          box.textContent = "Transcript file exists, no recent summary events yet.";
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
        box.textContent = "Could not load live transcript.";
      }
    }
    const refTBtn = document.getElementById("refreshTranscriptBtn");
    if (refTBtn) {
      refTBtn.addEventListener("click", loadTranscript);
      loadTranscript();
    }

    const formEl = document.getElementById("inspActionForm");
    if (formEl) {
      formEl.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        const fd = new FormData(formEl);
        const act = formEl.dataset.formAction;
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
          <div class="meta-cell-label" style="margin-bottom:4px">Insert Position</div>
          <select name="insert_position" id="qaInsertPosSel">
            <option value="bottom" selected>Bottom (default)</option>
            <option value="top">Top of queue</option>
          </select>
        </label>`;
    const bodyHtml = `
      <form class="inline-form" id="quickAddForm">
        <label>
          <div class="meta-cell-label" style="margin-bottom:4px">Action Type</div>
          <select name="kind" id="qaKindSel">
            <option value="bug" ${defaultKind === "bug" ? "selected" : ""}>New Bug Report (BUG-NN)</option>
            <option value="idea" ${defaultKind === "idea" ? "selected" : ""}>New Deferred Idea Card</option>
            <option value="card" ${defaultKind === "card" ? "selected" : ""}>New Epic Work Card</option>
            <option value="inbox" ${defaultKind === "inbox" ? "selected" : ""}>Queue Owner Inbox Directive</option>
            ${wchStreams.length ? `<option value="watchlist" ${defaultKind === "watchlist" ? "selected" : ""}>Add Watchlist Row</option>` : ""}
          </select>
        </label>
        <label id="qaEpicRow">
          <div class="meta-cell-label" style="margin-bottom:4px">Target Epic</div>
          <select name="epic_id" id="qaEpicSel">
            ${epics.map((e) => `<option value="${esc(e.id)}" ${e.id === defaultEpicId ? "selected" : ""}>${esc(e.id)} — ${esc(e.title.slice(0, 48))}</option>`).join("")}
          </select>
        </label>
        <label id="qaSeverityRow">
          <div class="meta-cell-label" style="margin-bottom:4px">Bug Severity</div>
          <select name="severity" id="qaSeveritySel">
            <option value="P0">P0 — Blocker / Broken Core Flow</option>
            <option value="P1" selected>P1 — High Impact Bug</option>
            <option value="P2">P2 — Medium / Edge Case</option>
            <option value="P3">P3 — Low / Polish</option>
          </select>
        </label>
        ${insertPosRowHtml}
        <label id="qaTitleRow">
          <div class="meta-cell-label" style="margin-bottom:4px">Title / Item Name</div>
          <input name="title" type="text" required autofocus placeholder="${defaultKind === "bug" ? "Short symptom summary…" : "Concise title or tool name…"}">
        </label>
        <label id="qaUrlRow" hidden>
          <div class="meta-cell-label" style="margin-bottom:4px">URL / Repo (optional)</div>
          <input name="url" type="url" placeholder="https://…">
        </label>
        <label>
          <div class="meta-cell-label" style="margin-bottom:4px">Details / Repro / Directive</div>
          <textarea name="details" placeholder="Repro steps, expected vs actual, scope, or instruction for agents…">${relatedCardUid ? `Found while reviewing ${esc(relatedCardUid)}.\n` : ""}</textarea>
        </label>
        <label id="qaTagsRow">
          <div class="meta-cell-label" style="margin-bottom:4px">Tags (comma-separated, optional)</div>
          <input name="tags" type="text" placeholder="bug, ux, security">
        </label>
        <div style="display:flex;gap:8px">
          <button type="submit" class="btn btn-primary">Save to EOS</button>
        </div>
      </form>
    `;
    openInspector({
      title: defaultKind === "bug" ? "Report Bug to EOS" : "Quick Add to EOS",
      badgesHtml: defaultKind === "bug" ? '<span class="pill pill-bug">BUG</span><span class="pill pill-writable">Atomic Write</span>' : '<span class="pill pill-writable">Atomic Write</span>',
      bodyHtml,
    });
    const kindSel = document.getElementById("qaKindSel");
    const epicSel = document.getElementById("qaEpicSel");
    const sevSel = document.getElementById("qaSeveritySel");
    const insertPosRow = document.getElementById("qaInsertPosRow");
    const insertPosSel = document.getElementById("qaInsertPosSel");
    let userTouchedInsertPos = false;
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
      if (insertPosRow) insertPosRow.hidden = k !== "bug" && k !== "card";
      document.getElementById("qaUrlRow").hidden = k !== "watchlist";
      document.getElementById("qaTagsRow").hidden = k === "inbox" || k === "watchlist";
      if (!options.epicId) {
        if (k === "idea" && ideasEpic) epicSel.value = ideasEpic.id;
        else if ((k === "bug" || k === "card") && activeEpic) epicSel.value = activeEpic.id;
      }
      syncInsertPosForSeverity();
    };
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

    document.getElementById("quickAddForm").addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const fd = new FormData(ev.target);
      const kind = fd.get("kind");
      const insertPos = String(fd.get("insert_position") || "bottom");
      let ok = null;
      if (kind === "bug") {
        ok = await quickAddCardRequest({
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
        });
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
        ok = await quickAddCardRequest({
          epic_id: fd.get("epic_id"),
          title: fd.get("title"),
          status: "todo",
          insert_position: insertPos,
          scope: fd.get("details") || fd.get("title"),
          tags: fd.get("tags") || "",
        });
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
          notes: fd.get("details") || "Added via EOS Dashboard",
        });
      }
      if (ok && inspectorDialog.open) inspectorDialog.close();
    });
  }

  function openDecisionInspector(uid) {
    const d = decisionByUid(uid);
    if (!d) return;
    const badges = [
      `<span class="pill pill-mono">${esc(d.id)}</span>`,
      `<span class="pill pill-mono">${esc(d.epic_id)}</span>`,
      d.standing ? `<span class="pill pill-ready">Standing</span>` : "",
      d.date ? `<span class="pill">${esc(d.date)}</span>` : "",
    ];
    const metaCells = [
      `<div><div class="meta-cell-label">File</div><div class="meta-cell-val"><code>${esc(d.rel_path)}</code></div></div>`,
      d.supersedes.length ? `<div><div class="meta-cell-label">Supersedes</div><div class="meta-cell-val">${d.supersedes.map(esc).join(", ")}</div></div>` : "",
      d.cited_by.length
        ? `<div><div class="meta-cell-label">Cited By</div><div class="meta-cell-val">${d.cited_by.map((c) => `<button type="button" class="btn btn-sm" data-open-item="${esc(c)}">${esc(c)}</button>`).join(" ")}</div></div>`
        : "",
    ].filter(Boolean);
    openInspector({
      title: d.title,
      badgesHtml: badges.join(""),
      bodyHtml: `<div class="meta-grid">${metaCells.join("")}</div><div class="md-body">${renderMarkdown(d.markdown, d)}</div>`,
    });
  }

  // --- Header & Tab Switching ---
  function updateHeader() {
    const m = SNAP.meta || {};
    const c = m.counts || {};
    document.getElementById("repoTitle").textContent = m.repo_name || m.repo_id || "EOS Dashboard";
    const metaBits = [
      `<span>Repo: <code>${esc(m.repo_id || "")}</code></span>`,
      m.eos_version ? `<span class="pill pill-mono">EOS v${esc(m.eos_version)}</span>` : "",
      `<span>Generated: ${esc(m.generated_at || "")}</span>`,
      `<span class="pill pill-mono">#${esc(m.snapshot_hash || "")}</span>`,
    ].filter(Boolean);
    const boardCtrl = (SNAP.board && SNAP.board.control) || {};
    if (boardCtrl.paused) {
      metaBits.push(`<span class="pill pill-danger">⏸ METASWARM PAUSED</span>`);
    }
    if (LIVE_API) {
      metaBits.push(
        RUNTIME.writable
          ? `<span class="pill pill-writable">Control Plane Active (Claimed Cards Locked)</span>`
          : `<span class="pill pill-live">Live Read-Only Server</span>`
      );
      document.getElementById("refreshBtn").hidden = false;
      const arWrap = document.getElementById("autoRefreshWrap");
      const arChk = document.getElementById("autoRefreshChk");
      if (arWrap) arWrap.hidden = false;
      if (arChk) arChk.checked = Boolean(state.autoRefresh);
      const settingsBtn = document.getElementById("settingsBtn");
      if (settingsBtn && RUNTIME.settings_api) settingsBtn.hidden = false;
    }
    document.getElementById("quickAddBtn").hidden = !RUNTIME.writable;
    if (m.exclude_private && m.private_streams_omitted > 0) {
      metaBits.push(`<span class="pill pill-private">${m.private_streams_omitted} private stream(s) omitted</span>`);
    }
    document.getElementById("repoMeta").innerHTML = metaBits.join(" ");

    document.getElementById("count-kanban").textContent = String(c.items || 0);
    document.getElementById("count-epics").textContent = String(c.epics || 0);
    document.getElementById("count-dag").textContent = String(SNAP.dag && SNAP.dag.nodes ? SNAP.dag.nodes.length : 0);
    document.getElementById("count-knowledge").textContent = String(c.knowledge_nodes || 0);
    syncReasoningTab();
    document.getElementById("count-audit").textContent = String(
      (c.decisions || 0) + (c.stale_evidence || 0) + (c.awaiting_owner || 0) + (c.owner_inbox_pending || 0)
    );
    syncBoardTab();
  }

  function hasBoardTab() {
    const b = SNAP.board || {};
    const pres = Array.isArray(b.presence) ? b.presence : [];
    const comp = Array.isArray(b.recently_completed) ? b.recently_completed : [];
    const msgs = Array.isArray(b.messages) ? b.messages : [];
    const res = Array.isArray(b.reservations) ? b.reservations : [];
    const arcs = Array.isArray(b.archives) ? b.archives : [];
    const paused = Boolean(b.control && b.control.paused);
    return Boolean((b.active_count || 0) > 0 || pres.length > 0 || comp.length > 0 || msgs.length > 0 || res.length > 0 || arcs.length > 0 || paused || RUNTIME.board_post_api);
  }

  function setTab(tabName, updateHash) {
    const valid = ["overview", "kanban", "epics", "dag", "knowledge", "audit"];
    if (SNAP.reasoning) valid.push("reasoning");
    if (hasBoardTab()) valid.push("board");
    if (!valid.includes(tabName)) tabName = "overview";
    if (state.tab === "dag" && tabName !== "dag") {
      stopDagRuntime();
    }
    state.tab = tabName;
    let activeBtn = null;
    document.querySelectorAll(".tab-btn").forEach((btn) => {
      const isSelected = btn.dataset.tab === tabName;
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
      panel.classList.toggle("active", panel.id === `panel-${tabName}`);
    });
    if (updateHash !== false && window.location.hash !== `#${tabName}`) {
      history.replaceState(null, "", `#${tabName}`);
    }
    renderActiveTab();
  }

  function renderActiveTab() {
    if (state.tab === "overview") renderOverview();
    else if (state.tab === "kanban") renderKanban();
    else if (state.tab === "epics") renderEpics();
    else if (state.tab === "dag") renderDag();
    else if (state.tab === "knowledge") renderKnowledge();
    else if (state.tab === "audit") renderAudit();
    else if (state.tab === "reasoning" && SNAP.reasoning) renderReasoning();
    else if (state.tab === "board" && hasBoardTab()) renderBoard();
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

  function syncReasoningTab() {
    const existing = document.getElementById("tab-reasoning");
    if (!SNAP.reasoning) {
      if (existing) existing.remove();
      const panel = document.getElementById("panel-reasoning");
      if (panel) panel.remove();
      return;
    }
    if (!existing) {
      const anchor = document.getElementById("tab-knowledge");
      const btn = document.createElement("button");
      btn.className = "tab-btn";
      btn.setAttribute("role", "tab");
      btn.id = "tab-reasoning";
      btn.setAttribute("aria-selected", "false");
      btn.setAttribute("aria-controls", "panel-reasoning");
      btn.dataset.tab = "reasoning";
      btn.innerHTML = 'Reasoning <span class="tab-count" id="count-reasoning">0</span>';
      btn.addEventListener("click", () => setTab("reasoning"));
      anchor.insertAdjacentElement("afterend", btn);
      const panel = document.createElement("section");
      panel.id = "panel-reasoning";
      panel.className = "tab-panel";
      panel.setAttribute("role", "tabpanel");
      panel.setAttribute("aria-labelledby", "tab-reasoning");
      document.getElementById("panel-knowledge").insertAdjacentElement("afterend", panel);
    }
    document.getElementById("count-reasoning").textContent = String((SNAP.reasoning.counts || {}).links || 0);
  }

  function renderReasoning() {
    const el = document.getElementById("panel-reasoning");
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
      if (n.kind === "card") return `<button type="button" class="btn btn-sm" data-open-item="${esc(n.epic + "/" + n.id)}">Open card</button>`;
      if (n.kind === "decision") return `<button type="button" class="btn btn-sm" data-open-decision="${esc(n.epic + "/" + n.id)}">Open decision</button>`;
      return `<button type="button" class="btn btn-sm" data-kpi-jump="knowledge" data-reason-kg="${esc(k)}">In Knowledge Graph</button>`;
    };

    const kpis = [
      ["Links", c.links],
      ["Live heads", c.live_heads],
      ["Dead heads", c.dead_heads],
      ["Refuted", c.refuted],
      ["Contested", c.contested],
      ["Undermined", c.undermined],
      ["Stale premise", c.stale_premise],
      ["Errors", c.errors],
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
        return `<div class="list-row" style="padding:6px 0;border-bottom:1px solid var(--border)"><span class="pill ${h.live ? "pill-live" : "pill-danger"}">${h.live ? "LIVE" : "DEAD"}</span> ${chain}</div>`;
      })
      .join("");

    const con = R.contested || {};
    const section = (title, rows, detail) =>
      `<div style="margin:8px 0"><strong>${esc(title)} (${rows.length})</strong>${
        rows.length
          ? rows.filter((r) => hit(r.key)).map((r) => `<div style="padding:3px 0">${nodeBtn(r.key)} <span style="font-size:12px;color:var(--text-secondary)">${detail(r)}</span></div>`).join("")
          : '<div style="font-size:12px;color:var(--text-muted)">none</div>'
      }</div>`;
    const keys = (xs) => (xs || []).map((k) => esc(k.split("/").slice(2).join("/"))).join(", ");
    const review =
      section("Refuted", con.refuted || [], (r) => (r.by && r.by.length ? "by " + keys(r.by) : "verdict refuted") + (r.ignored && r.ignored.length ? " (ignored, marked refuted: " + keys(r.ignored) + ")" : "")) +
      section("Contested", con.contested || [], (r) => "contradicts " + keys(r.with)) +
      section("Undermined", con.undermined || [], (r) => "refuted premise " + keys(r.refuted_premises)) +
      section("Stale premise", con.stale_premise || [], (r) => "superseded premise " + keys(r.superseded_premises));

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
      return out.length ? out.join("") : '<div style="font-size:12px;color:var(--text-muted)">none</div>';
    };
    let explorer = '<div class="empty-state">No reasoning links yet.</div>';
    if (sel) {
      const n = byKey.get(sel);
      const other = edges.filter((e) => (e.from === sel || e.to === sel) && !["supports", "derives_from"].includes(e.rel));
      const latest = (n.flags && n.flags.superseded) ? `<div style="margin:6px 0">Latest version: ${n.flags.superseded.head ? nodeBtn(n.flags.superseded.head) : `<span class="pill pill-danger">${esc(n.flags.superseded.walk)}: no single head</span>`}</div>` : "";
      explorer = `
        <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">${nodeBtn(sel)} ${openBtn(sel)}</div>
        ${latest}
        <div style="margin-top:8px"><strong>Rests on (premises, upstream)</strong>${tree(sel, premisesOf, "up")}</div>
        <div style="margin-top:8px"><strong>Leads to (conclusions, downstream)</strong>${tree(sel, conclusionsOf, "down")}</div>
        <div style="margin-top:8px"><strong>Other links</strong>${
          other.length
            ? other.map((e) => `<div style="padding:2px 0"><span class="pill pill-mono" style="color:${REASON_COLORS[e.rel]}">${esc(e.from === sel ? e.rel : e.rel + " (from)")}</span> ${nodeBtn(e.from === sel ? e.to : e.from)}</div>`).join("")
            : '<div style="font-size:12px;color:var(--text-muted)">none</div>'
        }</div>`;
    }
    const options = nodes
      .filter((n) => hit(n.key))
      .map((n) => `<option value="${esc(n.key)}" ${n.key === sel ? "selected" : ""}>${esc(n.kind + " " + n.epic + "/" + n.id + (n.title ? ": " + n.title.slice(0, 60) : ""))}</option>`)
      .join("");

    el.innerHTML = `
      <div class="toolbar"><div class="toolbar-group">
        <input type="search" id="reasonSearch" placeholder="Filter reasoning items…" value="${esc(state.reasonQuery || "")}" style="min-width:240px">
        <select id="reasonSel" aria-label="Item to explore">${options}</select>
        <span style="font-size:12px;color:var(--text-secondary)">${legend}</span>
      </div></div>
      <div class="kpi-grid" style="grid-template-columns:repeat(8,minmax(0,1fr));margin:12px 0">${kpis}</div>
      ${problems ? `<div class="panel" style="margin-bottom:12px"><strong>Relation errors</strong>${problems}</div>` : ""}
      ${cautions ? `<div class="panel" style="margin-bottom:12px"><strong>Relation warnings (${(R.warnings || []).length})</strong><div style="font-size:12px;color:var(--text-secondary)">A verdict that disagrees with a link. Correct the record or review it.</div>${cautions}</div>` : ""}
      <div style="display:grid;grid-template-columns:minmax(0,1.2fr) minmax(0,1fr);gap:12px">
        <div>
          <div class="panel" style="margin-bottom:12px"><h3 style="margin:0 0 6px;font-size:15px">Chain explorer</h3>${explorer}</div>
          <div class="panel"><h3 style="margin:0 0 6px;font-size:15px">Latest versions (supersession chains, oldest → head)</h3>${headRows || '<div style="font-size:12px;color:var(--text-muted)">No supersession chains.</div>'}</div>
        </div>
        <div class="panel"><h3 style="margin:0 0 6px;font-size:15px">Needs review</h3>
          <div style="font-size:12px;color:var(--text-secondary)">Derived states are review signals, not verdicts.</div>${review}</div>
      </div>`;

    const search = document.getElementById("reasonSearch");
    search.addEventListener("input", (e) => { state.reasonQuery = e.target.value; renderReasoning(); const s2 = document.getElementById("reasonSearch"); s2.focus(); s2.setSelectionRange(s2.value.length, s2.value.length); });
    document.getElementById("reasonSel").addEventListener("change", (e) => { state.reasonSelected = e.target.value; renderReasoning(); });
    el.querySelectorAll("[data-reason-select]").forEach((b) => b.addEventListener("click", () => { state.reasonSelected = b.dataset.reasonSelect; renderReasoning(); }));
    el.querySelectorAll("[data-reason-kg]").forEach((b) => b.addEventListener("click", () => { state.kgSelectedNodeId = b.dataset.reasonKg; }));
  }

  // --- Dynamic Board & Presence tab (shown when presence, messages, reservations, or writable API exist) ---
  function syncBoardTab() {
    const existing = document.getElementById("tab-board");
    if (!hasBoardTab()) {
      if (existing) existing.remove();
      const panel = document.getElementById("panel-board");
      if (panel) panel.remove();
      return;
    }
    if (!existing) {
      const anchor = document.getElementById("tab-audit");
      const btn = document.createElement("button");
      btn.className = "tab-btn";
      btn.setAttribute("role", "tab");
      btn.id = "tab-board";
      btn.setAttribute("aria-selected", String(state.tab === "board"));
      btn.setAttribute("aria-controls", "panel-board");
      btn.dataset.tab = "board";
      btn.innerHTML = 'Board &amp; Presence <span class="tab-count" id="count-board">0</span>';
      btn.addEventListener("click", () => setTab("board"));
      anchor.insertAdjacentElement("afterend", btn);

      const panel = document.createElement("section");
      panel.id = "panel-board";
      panel.className = state.tab === "board" ? "tab-panel active" : "tab-panel";
      panel.setAttribute("role", "tabpanel");
      panel.setAttribute("aria-labelledby", "tab-board");
      document.getElementById("panel-audit").insertAdjacentElement("afterend", panel);
    }
    const b = SNAP.board || {};
    const pres = Array.isArray(b.presence) ? b.presence : [];
    const msgs = Array.isArray(b.messages) ? b.messages : [];
    const badgeCount = pres.length || msgs.length;
    const countEl = document.getElementById("count-board");
    if (countEl) countEl.textContent = String(badgeCount);
  }

  function formatRelativeAge(seconds) {
    if (typeof seconds !== "number" || !Number.isFinite(seconds)) return "just now";
    if (seconds < 60) return `${Math.max(0, Math.round(seconds))}s ago`;
    if (seconds < 3600) return `${Math.round(seconds / 60)}m ago`;
    return `${(seconds / 3600).toFixed(1)}h ago`;
  }

  function formatRemainingTtl(seconds) {
    if (typeof seconds !== "number" || !Number.isFinite(seconds) || seconds <= 0) return "expired";
    if (seconds < 60) return `${Math.round(seconds)}s left`;
    if (seconds < 3600) return `${Math.round(seconds / 60)}m left`;
    return `${(seconds / 3600).toFixed(1)}h left`;
  }

  function findItemUidByCardRef(epicId, cardId) {
    if (!cardId) return null;
    const items = SNAP.items || [];
    if (epicId) {
      const exact = items.find((it) => it.item_kind === "card" && it.epic_id === epicId && it.id === cardId);
      if (exact) return exact.uid;
    }
    const byId = items.find((it) => it.item_kind === "card" && it.id === cardId);
    return byId ? byId.uid : null;
  }

  function renderPauseBannerHtml(control) {
    if (!control || !control.paused) return "";
    const who = control.paused_by || "owner";
    const reason = control.reason || "Hold for further instructions";
    const ts = control.paused_at ? ` · ${control.paused_at}` : "";
    return `<div class="board-pause-banner" role="alert">
      <div>
        <strong>⏸ METASWARM PAUSED BY ${esc(String(who).toUpperCase())}</strong><span style="font-size:12px;color:var(--text-secondary)">${esc(ts)}</span>
        <div style="font-size:13px;margin-top:3px;color:var(--text-primary)">${esc(reason)}</div>
        <div style="font-size:11.5px;color:var(--text-secondary);margin-top:2px">New claims &amp; reservations are blocked. Active swarms finish their current atomic step cleanly and hold until resumed.</div>
      </div>
      ${
        RUNTIME.writable && RUNTIME.board_resume_api
          ? `<button type="button" class="btn btn-ok btn-sm" data-open-board-resume>▶ Resume Swarms</button>`
          : ""
      }
    </div>`;
  }

  function openBoardPauseModal() {
    if (!RUNTIME.board_pause_api) {
      showToast("Pause requires `--writable` live server.", "warn");
      return;
    }
    openInspector({
      title: "Pause All Swarms (Emergency Interrupt)",
      badgesHtml: '<span class="pill pill-danger">Emergency Control</span><span class="pill pill-mono">.eos-board/control.json</span>',
      bodyHtml: `
        <p style="margin-top:0;font-size:13px;color:var(--text-secondary)">
          Broadcasting a pause immediately blocks new <code>epic.py claim</code> and <code>board reserve</code> calls and surfaces a loud
          warning banner to every active swarm so agents finish their current atomic step cleanly and hold for your instructions.
        </p>
        <form id="boardPauseForm" class="inline-form">
          <label style="font-size:12px;font-weight:600">Pause Instruction / Message to All Swarms
            <textarea name="message" required rows="3" placeholder="e.g. Hold up — finish your current step and wait for schema review before starting new cards."></textarea>
          </label>
          <div style="display:flex;gap:8px;justify-content:flex-end">
            <button type="button" class="btn btn-sm" onclick="document.getElementById('inspectorDialog').close()">Cancel</button>
            <button type="submit" class="btn btn-danger btn-sm">⏸ Broadcast Pause to @all</button>
          </div>
        </form>
      `,
    });
    const form = document.getElementById("boardPauseForm");
    if (form) {
      form.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        const fd = new FormData(form);
        const msg = String(fd.get("message") || "").trim();
        if (!msg) return;
        try {
          const res = await fetch(RUNTIME.board_pause_api, {
            method: "POST",
            headers: { "Content-Type": "application/json", "X-EOS-CSRF": RUNTIME.csrf_token || "" },
            body: JSON.stringify({ message: msg, by: "owner" }),
          });
          const data = await res.json();
          if (!res.ok) {
            showToast(data.message || data.error || "Failed to pause swarms.", "error");
            return;
          }
          if (data.board) SNAP.board = data.board;
          inspectorDialog.close();
          updateHeader();
          renderActiveTab();
          showToast("Metaswarm paused and warning broadcast to @all.", "warn");
        } catch (err) {
          showToast("Could not reach local pause endpoint.", "error");
        }
      });
    }
  }

  function openBoardResumeModal() {
    if (!RUNTIME.board_resume_api) {
      showToast("Resume requires `--writable` live server.", "warn");
      return;
    }
    openInspector({
      title: "Resume Swarms (Lift Pause)",
      badgesHtml: '<span class="pill pill-ready">Resume Control</span>',
      bodyHtml: `
        <p style="margin-top:0;font-size:13px;color:var(--text-secondary)">
          Lifts the emergency hold, unlocks <code>epic.py claim</code> &amp; <code>board reserve</code>, and posts your resume message to <code>@all</code>.
        </p>
        <form id="boardResumeForm" class="inline-form">
          <label style="font-size:12px;font-weight:600">Resume Message (optional)
            <textarea name="message" rows="2" placeholder="e.g. Pause lifted — proceed with the next ready cards."></textarea>
          </label>
          <div style="display:flex;gap:8px;justify-content:flex-end">
            <button type="button" class="btn btn-sm" onclick="document.getElementById('inspectorDialog').close()">Cancel</button>
            <button type="submit" class="btn btn-ok btn-sm">▶ Lift Pause &amp; Resume</button>
          </div>
        </form>
      `,
    });
    const form = document.getElementById("boardResumeForm");
    if (form) {
      form.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        const fd = new FormData(form);
        const msg = String(fd.get("message") || "").trim();
        try {
          const res = await fetch(RUNTIME.board_resume_api, {
            method: "POST",
            headers: { "Content-Type": "application/json", "X-EOS-CSRF": RUNTIME.csrf_token || "" },
            body: JSON.stringify({ message: msg, by: "owner" }),
          });
          const data = await res.json();
          if (!res.ok) {
            showToast(data.message || data.error || "Failed to resume swarms.", "error");
            return;
          }
          if (data.board) SNAP.board = data.board;
          inspectorDialog.close();
          updateHeader();
          renderActiveTab();
          showToast("Pause lifted — swarms resumed.", "success");
        } catch (err) {
          showToast("Could not reach local resume endpoint.", "error");
        }
      });
    }
  }

  function openBoardArchiveModal() {
    if (!RUNTIME.board_archive_api) {
      showToast("Archiving requires `--writable` live server.", "warn");
      return;
    }
    const b = SNAP.board || {};
    const msgCnt = b.total_messages != null ? b.total_messages : (b.messages || []).length;
    const compCnt = (b.recently_completed || []).length;
    openInspector({
      title: "Archive & Clear Active Board",
      badgesHtml: '<span class="pill pill-mono">Non-Destructive Archive</span><span class="pill">.eos-board/archive/</span>',
      bodyHtml: `
        <p style="margin-top:0;font-size:13px;color:var(--text-secondary)">
          <strong>Nothing is deleted.</strong> All <strong>${esc(msgCnt)}</strong> active board message(s) will be saved to an immutable
          archive file under <code>.eos-board/archive/&lt;epic&gt;/board-NNN.jsonl</code> and indexed in <code>.eos-board/archive/index.json</code>
          (searchable by both humans and agents). Active sessions and active reservations are never touched.
        </p>
        <form id="boardArchiveForm" class="inline-form">
          <label style="font-size:12px;font-weight:600">Archive Reason / Label
            <input name="reason" type="text" value="Started fresh board session" required placeholder="e.g. Finished EPIC_001 run, starting Phase 2">
          </label>
          <label style="font-size:12px;font-weight:600">Epic / Session Folder Name <span style="font-weight:400;color:var(--text-muted)">(optional — auto-detected from messages if blank)</span>
            <input name="epic" type="text" placeholder="e.g. EPIC_001_LAB">
          </label>
          <label style="display:flex;align-items:center;gap:8px;font-size:12.5px;cursor:pointer">
            <input name="clear_released" type="checkbox" checked>
            <span>Also clear ${esc(compCnt)} stale released/completed session row(s) (keeps active sessions &amp; reservations)</span>
          </label>
          <div style="display:flex;gap:8px;justify-content:flex-end;margin-top:6px">
            <button type="button" class="btn btn-sm" onclick="document.getElementById('inspectorDialog').close()">Cancel</button>
            <button type="submit" class="btn btn-primary btn-sm">Confirm Archive &amp; Clear Board</button>
          </div>
        </form>
      `,
    });
    const form = document.getElementById("boardArchiveForm");
    if (form) {
      form.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        const fd = new FormData(form);
        try {
          const res = await fetch(RUNTIME.board_archive_api, {
            method: "POST",
            headers: { "Content-Type": "application/json", "X-EOS-CSRF": RUNTIME.csrf_token || "" },
            body: JSON.stringify({
              confirm: true,
              reason: String(fd.get("reason") || "Started fresh board session").trim(),
              epic: String(fd.get("epic") || "").trim(),
              clear_released_presence: fd.get("clear_released") === "on",
              archived_by: "owner",
            }),
          });
          const data = await res.json();
          if (!res.ok) {
            showToast(data.message || data.error || "Failed to archive board.", "error");
            return;
          }
          if (data.board) SNAP.board = data.board;
          state.boardArchiveSelected = "";
          state.boardArchiveData = null;
          state.boardSearchHits = null;
          inspectorDialog.close();
          updateHeader();
          renderActiveTab();
          showToast(
            data.archive_id
              ? `Archived ${data.archived_messages} message(s) to ${data.archive_id} and started a fresh board.`
              : "Cleared stale completed rows — board is fresh.",
            "success"
          );
        } catch (err) {
          showToast("Could not reach local board archive endpoint.", "error");
        }
      });
    }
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

    const b = SNAP.board || { active_count: 0, presence: [], recently_completed: [], messages: [], reservations: [], control: {}, archives: [] };
    const pres = Array.isArray(b.presence) ? b.presence : [];
    const completed = Array.isArray(b.recently_completed) ? b.recently_completed : [];
    const activeMsgs = Array.isArray(b.messages) ? b.messages : [];
    const reservations = Array.isArray(b.reservations) ? b.reservations : [];
    const control = b.control || { paused: false };
    const archives = Array.isArray(b.archives) ? b.archives : [];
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

    const filterDefs = [
      { key: "all", label: "All", match: () => true },
      { key: "handoff", label: "Handoff", match: (m) => m.kind === "handoff" },
      { key: "qa", label: "Question / Answer", match: (m) => m.kind === "question" || m.kind === "answer" },
      { key: "proposal", label: "Proposal", match: (m) => m.kind === "proposal" },
      { key: "debug", label: "Debug", match: (m) => m.kind === "debug" },
      { key: "warning", label: "Warning", match: (m) => m.kind === "warning" },
      { key: "request", label: "Request", match: (m) => m.kind === "request" },
      { key: "note", label: "Note", match: (m) => (m.kind || "note") === "note" || m.kind === "reservation" },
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
    const filteredMsgs = msgs
      .filter((m) => activeFilter.match(m))
      .filter((m) =>
        !q || matchesQuery(`${m.id} ${m.from_agent} ${m.to} ${m.kind || ""} ${m.card || ""} ${m.epic || ""} ${m.message} ${(m.paths || []).join(" ")}`, q)
      )
      .slice()
      .sort((a, b2) => String(b2.ts || "").localeCompare(String(a.ts || "")));

    const kpis = [
      {
        label: "Active Sessions",
        val: pres.length,
        sub: pres.length
          ? `${uniqueTools.length} tool${uniqueTools.length === 1 ? "" : "s"} · ${uniqueHosts.length || 1} host${uniqueHosts.length === 1 ? "" : "s"}`
          : completed.length
          ? `${completed.length} recently completed`
          : "All quiet",
        color: pres.length ? "var(--claimed)" : completed.length ? "var(--ok)" : "",
      },
      {
        label: "Active Reservations",
        val: reservations.length,
        sub: "Atomic epic / card / path locks",
        color: reservations.length ? "var(--purple)" : "",
      },
      {
        label: "Board Messages",
        val: totalActiveMsgs,
        sub: `${threadCounts.size} thread${threadCounts.size === 1 ? "" : "s"}${archivedMsgsCount ? ` · +${archivedMsgsCount} archived` : ""}`,
        color: "var(--accent)",
      },
      {
        label: completed.length && !pres.length ? "Recently Completed" : "Swarm Coordinators",
        val: completed.length && !pres.length
          ? completed.length
          : pres.filter((p) => p.role === "coordinator" || p.role === "program-lead").length,
        sub: completed.length && !pres.length
          ? "Finished & released cleanly"
          : `${completed.length} completed · peer coordinators`,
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
              : '<span style="color:var(--text-muted)">idle</span>';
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
              <td>${wtBits || '<span style="color:var(--text-muted)">primary</span>'}</td>
              <td style="white-space:nowrap;color:var(--text-secondary)">${esc(seenTxt)}</td>
            </tr>`;
          })
          .join("")
      : `<tr><td colspan="8" class="empty-state">${
          completed.length
            ? "All sessions have finished and released cleanly (see Recently Completed below)."
            : "No active cross-session agents registered right now."
        }</td></tr>`;

    const completedSectionHtml = filteredCompleted.length
      ? `<div class="panel" style="margin-bottom:16px;border-color:color-mix(in srgb, var(--ok) 40%, var(--border))">
          <h2 class="section-heading">
            <span>Recently Completed / Released Sessions</span>
            <span class="pill pill-ready">✓ ${filteredCompleted.length} finished</span>
          </h2>
          <div class="board-table-wrap">
            <table class="data-table">
              <thead>
                <tr>
                  <th>Agent</th>
                  <th>Role</th>
                  <th>IDE / Tool</th>
                  <th>User @ Host</th>
                  <th>Completed Card</th>
                  <th>Completion Note</th>
                  <th>Finished</th>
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
                      <td style="font-size:12.5px;color:var(--text-secondary)">${esc(p.note || "Released cleanly")}</td>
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
                <span>Held by <strong>${esc(r.agent)}</strong></span>
                ${r.host ? `<span>· ${esc(r.host)}</span>` : ""}
                ${r.expires_at ? `<span>· expires ${esc(r.expires_at)}</span>` : ""}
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
              ? `<span class="pill pill-mono" title="From archived chunk">${esc(m.source)}</span>`
              : "";
            const pathsRow = (m.paths || []).length
              ? `<div class="meta-chip-list" style="margin-top:4px">${m.paths.map((p) => `<span class="pill pill-mono">${esc(p)}</span>`).join("")}</div>`
              : "";
            return `<article class="board-msg-card is-kind-${esc(kind)}${isReply ? " is-reply" : ""}">
              <div class="board-msg-head">
                <div class="board-msg-meta">
                  ${srcPill}
                  <span class="pill pill-kind-${esc(kind)}">${esc(kind)}</span>
                  <strong>${esc(m.from_agent)}</strong>
                  <span style="color:var(--text-muted)">→</span>
                  <span class="pill pill-mono">${esc(m.to || "@all")}</span>
                  ${isReply ? `<span class="pill pill-mono" title="Replying to ${esc(m.reply_to)}">↳ reply to ${esc(parentMsg ? parentMsg.from_agent : m.reply_to)}</span>` : ""}
                  ${tCount > 1 && !isReply ? `<span class="pill">Thread · ${tCount} msgs</span>` : ""}
                  ${cardPill}
                </div>
                <div class="board-msg-meta">
                  <span>${esc(m.ts || "")}</span>
                  ${m.from_tool ? `<span class="pill pill-mono">${esc(m.from_tool)}</span>` : ""}
                  ${m.from_host ? `<span>${esc(m.from_host)}</span>` : ""}
                  ${
                    RUNTIME.writable && RUNTIME.board_post_api && !viewingArchive
                      ? `<button type="button" class="btn btn-sm" data-board-reply-id="${esc(m.id)}" data-board-reply-to="@${esc(m.from_agent)}">Reply</button>`
                      : ""
                  }
                </div>
              </div>
              <div class="board-msg-body">${esc(m.message)}</div>
              ${pathsRow}
            </article>`;
          })
          .join("")
      : '<div class="empty-state">No cross-session messages match this filter.</div>';

    const agentSuggestions = Array.from(new Set(["@all", ...pres.map((p) => `@${p.agent}`)]));
    const composeHtml =
      RUNTIME.writable && RUNTIME.board_post_api
        ? `<div class="panel">
            <h2 class="section-heading">
              <span>Post Cross-Session Message</span>
              <span class="pill pill-writable">Writable</span>
            </h2>
            <form id="boardTabPostForm" class="board-compose-form">
              <div class="board-compose-row">
                <label>To
                  <input id="boardComposeTo" name="to" type="text" list="boardAgentOptions" value="${esc(state.boardComposeTo || "@all")}" placeholder="@all or @agent">
                  <datalist id="boardAgentOptions">
                    ${agentSuggestions.map((a) => `<option value="${esc(a)}"></option>`).join("")}
                  </datalist>
                </label>
                <label>Kind
                  <select id="boardComposeKind" name="kind">
                    ${["note", "handoff", "question", "answer", "proposal", "debug", "warning", "request", "reservation"]
                      .map((k) => `<option value="${k}" ${state.boardComposeKind === k ? "selected" : ""}>${k}</option>`)
                      .join("")}
                  </select>
                </label>
                <label>Reply To (optional)
                  <input id="boardComposeReplyTo" name="reply_to" type="text" value="${esc(state.boardReplyTo || "")}" placeholder="MSG-… (optional)">
                </label>
              </div>
              <label>Message
                <textarea id="boardComposeMsg" name="message" required placeholder="Coordinate handoffs, ask another coordinator a question, flag a shared-DB test run, or propose an interface change…">${esc(state.boardDraftMessage || "")}</textarea>
              </label>
              <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap">
                <span style="font-size:11.5px;color:var(--text-muted)">Persisted atomically in gitignored <code>.eos-board/</code> · sync across devices via <code>epic.py board sync</code></span>
                <button type="submit" class="btn btn-primary btn-sm">Post Message</button>
              </div>
            </form>
          </div>`
        : `<div class="panel">
            <h2 class="section-heading">
              <span>Cross-Session Coordination CLI</span>
              <span class="pill">Read-Only View</span>
            </h2>
            <p style="margin:0 0 8px;font-size:12.5px;color:var(--text-secondary)">Restart with <code>epic.py site serve --writable</code> to compose, pause/resume, or archive directly from the Dashboard, or run from any terminal/IDE:</p>
            <pre style="margin:0;padding:10px 12px;border-radius:var(--radius-sm);background:#0f172a;color:#e2e8f0;font-size:11.5px;overflow-x:auto"><code>python eos/epic.py board post --from coordinator-a --to @coordinator-b --kind question --message "Ready to merge OTLP schema?"
python eos/epic.py board pause --message "Finish current step and hold for review"
python eos/epic.py board search "SummaryRecord"</code></pre>
          </div>`;

    const archiveSelectHtml =
      RUNTIME.board_archive_read_api && archives.length
        ? `<select id="boardArchiveSelect" aria-label="View active board or archived session">
            <option value="" ${!state.boardArchiveSelected ? "selected" : ""}>Active Board (${totalActiveMsgs} msgs)</option>
            ${archives
              .map(
                (a) =>
                  `<option value="${esc(a.id)}" ${state.boardArchiveSelected === a.id ? "selected" : ""}>Archive ${esc(a.id)} [${esc(a.epic || "general")}] · ${esc(a.count || 0)} msgs</option>`
              )
              .join("")}
          </select>`
        : "";

    const foldFooterHtml =
      !viewingSearch && (b.has_more_active || archives.length > 0)
        ? `<div class="board-fold-footer">
            <span>
              ${b.has_more_active ? `Showing latest ${activeMsgs.length} of ${totalActiveMsgs} active messages. ` : ""}
              ${
                archives.length
                  ? `<strong>${archives.length} archived chunk${archives.length === 1 ? "" : "s"}</strong> (${archivedMsgsCount} older msgs) indexed in <code>${esc(b.archive_index_path || ".eos-board/archive/index.json")}</code>.`
                  : ""
              }
            </span>
            <span>Use Search above or <code>epic.py board search "&lt;query&gt;"</code></span>
          </div>`
        : "";

    const controlBarHtml = `<div class="board-control-bar">
      <div class="board-control-group">
        ${
          LIVE_API
            ? `<label class="auto-refresh-toggle">
                <input id="boardAutoRefreshChk" type="checkbox" ${state.autoRefresh ? "checked" : ""}>
                <span>Live Auto-Refresh</span>
              </label>
              <span class="pill ${state.autoRefresh ? "pill-live" : ""}">${state.autoRefresh ? "Live · 3s" : "Manual refresh"}</span>`
            : `<span class="pill">Static Snapshot</span>`
        }
        ${control.paused ? `<span class="pill pill-danger">⏸ PAUSED</span>` : `<span class="pill pill-ready">Running</span>`}
      </div>
      <div class="board-control-group">
        ${
          RUNTIME.writable && RUNTIME.board_pause_api
            ? control.paused
              ? `<button type="button" class="btn btn-ok btn-sm" data-open-board-resume>▶ Resume Swarms</button>`
              : `<button type="button" class="btn btn-danger btn-sm" data-open-board-pause>⏸ Pause All Swarms</button>`
            : ""
        }
        ${
          RUNTIME.writable && RUNTIME.board_archive_api
            ? `<button type="button" class="btn btn-sm" data-open-board-archive>Archive &amp; Clear Board</button>`
            : ""
        }
      </div>
    </div>`;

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

      <div class="panel" style="margin-bottom:16px">
        <h2 class="section-heading">
          <span>Active Sessions &amp; Presence Roster</span>
          <span class="pill ${filteredPres.length ? "pill-claimed" : completed.length ? "pill-ready" : ""}">
            ${filteredPres.length ? `${filteredPres.length} active` : completed.length ? "✓ All sessions finished" : "0 active"}
          </span>
        </h2>
        <div class="board-table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>Agent</th>
                <th>Role</th>
                <th>IDE / Tool</th>
                <th>User @ Host</th>
                <th>Card</th>
                <th>Owned Paths</th>
                <th>Worktree / Branch</th>
                <th>Last Seen</th>
              </tr>
            </thead>
            <tbody>${rosterRows}</tbody>
          </table>
        </div>
      </div>

      ${completedSectionHtml}

      <div class="board-section-grid">
        <div class="panel">
          <h2 class="section-heading">
            <span>${
              viewingSearch
                ? `Search Results: “${esc(state.boardSearchQuery)}”`
                : viewingArchive
                ? `Archived Board: ${esc(state.boardArchiveSelected)}`
                : "Cross-Session Message Stream"
            }</span>
            <span class="pill">${filteredMsgs.length} of ${msgs.length}</span>
          </h2>
          ${
            RUNTIME.board_search_api || archiveSelectHtml
              ? `<div class="board-stream-controls">
                  ${
                    RUNTIME.board_search_api
                      ? `<input id="boardStreamSearch" type="search" value="${esc(state.boardSearchQuery || "")}" placeholder="Search active + archived board messages…">
                         <button type="button" id="boardStreamSearchBtn" class="btn btn-sm">Search</button>
                         ${viewingSearch ? '<button type="button" id="boardStreamSearchClear" class="btn btn-sm">Clear</button>' : ""}`
                      : ""
                  }
                  ${archiveSelectHtml}
                </div>`
              : ""
          }
          <div class="chip-bar" style="margin-top:0">
            ${filterDefs
              .map((f) => {
                const cnt = msgs.filter(f.match).length;
                const active = f.key === activeFilter.key;
                return `<button type="button" class="filter-chip" data-board-kind="${esc(f.key)}" aria-pressed="${active ? "true" : "false"}">${esc(f.label)} <span class="tab-count">${cnt}</span></button>`;
              })
              .join("")}
          </div>
          <div class="board-msg-list">${msgCards}</div>
          ${foldFooterHtml}
        </div>

        <div style="display:flex;flex-direction:column;gap:16px">
          ${
            filteredRes.length
              ? `<div class="panel" style="border-color:color-mix(in srgb, var(--purple) 45%, var(--border))">
                  <h2 class="section-heading">
                    <span>Active Reservations</span>
                    <span class="pill pill-prio">${filteredRes.length} active</span>
                  </h2>
                  <div class="board-res-list">${resCards}</div>
                </div>`
              : ""
          }
          ${composeHtml}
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

    const bArChk = el.querySelector("#boardAutoRefreshChk");
    if (bArChk) {
      bArChk.addEventListener("change", () => setAutoRefresh(bArChk.checked));
    }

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
            showToast(data.message || "Could not load archive.", "error");
            state.boardArchiveSelected = "";
            state.boardArchiveData = null;
          } else {
            state.boardArchiveData = data;
          }
        } catch (err) {
          showToast("Could not reach board archive endpoint.", "error");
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
        showToast("Board search failed.", "error");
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

    el.querySelectorAll("[data-board-reply-id]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.boardReplyTo = btn.dataset.boardReplyId || "";
        state.boardComposeTo = btn.dataset.boardReplyTo || "@all";
        const replyIn = el.querySelector("#boardComposeReplyTo");
        const toIn = el.querySelector("#boardComposeTo");
        const kindSel = el.querySelector("#boardComposeKind");
        const msgIn = el.querySelector("#boardComposeMsg");
        if (replyIn) replyIn.value = state.boardReplyTo;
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
        try {
          const res = await fetch(RUNTIME.board_post_api, {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
              "X-EOS-CSRF": RUNTIME.csrf_token || "",
            },
            body: JSON.stringify({
              from_agent: "owner",
              to: toVal,
              kind: kindVal,
              reply_to: replyVal || null,
              message: text,
            }),
          });
          const data = await res.json();
          if (!res.ok) {
            showToast(data.message || data.error || "Failed to post message.", "error");
            return;
          }
          if (data.board) {
            SNAP.board = data.board;
          }
          state.boardReplyTo = "";
          state.boardComposeTo = "@all";
          state.boardComposeKind = "note";
          state.boardDraftMessage = "";
          updateHeader();
          renderBoard();
          showToast(`Posted ${kindVal} message to ${toVal}.`, "ok");
        } catch (err) {
          showToast("Could not reach local EOS board endpoint.", "error");
        }
      });
    }
  }

  // --- Tab 1: Overview ---
  function renderOverview() {
    const el = document.getElementById("panel-overview");
    const c = (SNAP.meta && SNAP.meta.counts) || {};
    const streams = SNAP.streams || [];
    const items = SNAP.items || [];
    const q = (state.globalQuery || "").trim();
    const claimedItems = items
      .filter((i) => i.item_kind === "card" && i.claimed)
      .sort((a, b) => compareDates(a.updated_at, b.updated_at, "desc", { num: epicNumOf(a), key: a.id }, { num: epicNumOf(b), key: b.id }));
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
            <span>Search results for &ldquo;${esc(q)}&rdquo;</span>
            <span class="toolbar-group">
              <span class="pill">${totalHits ? totalHits + " top matches" : "0 matches"}</span>
              <button type="button" class="btn btn-sm" data-kpi-jump="knowledge">All in Knowledge Graph</button>
            </span>
          </h2>
          ${
            totalHits
              ? `<div class="list-stack">
                  ${matchedEpics
                    .map(
                      (e) => `<button type="button" class="list-row" data-jump-epic="${esc(e.id)}">
                        <div>
                          <div class="list-row-title"><span class="pill pill-mono">epic</span> <span class="pill pill-mono">${esc(e.id)}</span> ${esc(e.title)}</div>
                          <div class="list-row-meta">${esc(e.stream_title)} · ${esc(e.health)}</div>
                        </div>
                        <span class="pill">Open Epic</span>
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
                        <span class="pill">Decision</span>
                      </button>`
                    )
                    .join("")}
                </div>`
              : '<div class="empty-state">No epics, cards, or decisions matched your search.</div>'
          }
        </div>`;
    }

    const openBugs = items
      .filter((i) => i.item_kind === "card" && i.is_bug && !["done", "moved", "dropped"].includes(i.status))
      .sort((a, b) => severityRank(a) - severityRank(b) || compareDates(a.updated_at, b.updated_at, "desc", { num: epicNumOf(a), key: a.id }, { num: epicNumOf(b), key: b.id }));
    const activeRadarEpics = getSortedEpics(SNAP.epics || [], "newest")
      .filter((e) => ["attention", "active"].includes(e.health) || (e.status_summary && (e.status_summary.in_progress > 0 || e.status_summary.open_bugs > 0)))
      .sort((a, b) => {
        const ac = (a.status_summary && a.status_summary.in_progress) || 0;
        const bc = (b.status_summary && b.status_summary.in_progress) || 0;
        if (Boolean(ac) !== Boolean(bc)) return bc ? 1 : -1;
        const ab = (a.status_summary && a.status_summary.open_bugs) || 0;
        const bb = (b.status_summary && b.status_summary.open_bugs) || 0;
        if (Boolean(ab) !== Boolean(bb)) return bb ? 1 : -1;
        const aa = a.health === "attention" ? 0 : 1;
        const ba = b.health === "attention" ? 0 : 1;
        return compareDates(a.updated_at, b.updated_at, "desc", { num: epicNumOf(a), key: a.id }, { num: epicNumOf(b), key: b.id }) || (aa - ba);
      })
      .slice(0, 6);

    const kpis = [
      { label: "Streams", val: c.streams || 0, sub: `${c.epics || 0} epics · ${c.specs || 0} specs`, jump: "epics" },
      { label: "Claimed (Locked)", val: c.claimed || 0, sub: `Active agent work · ${c.held || 0} held`, color: c.claimed ? "var(--claimed)" : "", jump: "kanban-status" },
      { label: "Ready Now", val: c.ready_now || 0, sub: `${c.blocked || 0} blocked${openBugs.length ? ` · ${openBugs.length} open bug${openBugs.length === 1 ? "" : "s"}` : " · priority-ordered"}`, color: "var(--ok)", jump: "kanban-ready" },
      { label: "Completed", val: c.done || 0, sub: `of ${c.cards || 0} total EOS cards`, jump: "kanban-status" },
      { label: "Awaiting & Inbox", val: (c.awaiting_owner || 0) + (c.owner_inbox_pending || 0), sub: `${c.owner_inbox_pending || 0} pending inbox · ${c.overdue_ledger || 0} due ≤7d`, color: (c.awaiting_owner || c.owner_inbox_pending) ? "var(--warn)" : "", jump: "audit" },
      { label: "Knowledge Graph", val: c.knowledge_nodes || 0, sub: `${c.knowledge_edges || 0} edges · ${c.stale_evidence || 0} stale`, color: c.stale_evidence ? "var(--danger)" : "", jump: "knowledge" },
    ];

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

      ${
        openBugs.length
          ? `<div class="panel" style="border-color:var(--danger);margin-bottom:18px">
              <h2 class="section-heading">
                <span>Open Bugs Requiring Triage</span>
                <span class="toolbar-group">
                  <span class="pill pill-bug">${openBugs.length} open</span>
                  <button type="button" class="btn btn-sm" data-kpi-jump="kanban-bugs">Filter Bugs in Kanban</button>
                </span>
              </h2>
              <div class="list-stack">
                ${openBugs
                  .slice(0, 6)
                  .map(
                    (it) => `<button type="button" class="list-row" data-open-item="${esc(it.uid)}">
                      <div>
                        <div class="list-row-title">${bugBadgesHtml(it)} <span class="pill pill-mono">${esc(it.id)}</span> ${esc(it.title)}</div>
                        <div class="list-row-meta">${esc(it.epic_id)} · ${esc(statusLabel(it.effective_status))}${it.claimed ? " · Claimed by " + esc(it.claimed_by) : ""}</div>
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
                <span><span class="pulse-dot"></span> Actively Claimed by Agents (Locked Mid-Flight)</span>
                <span class="pill pill-claimed">${claimedItems.length}</span>
              </h2>
              <div class="list-stack">
                ${claimedItems
                  .slice(0, 8)
                  .map(
                    (it) => `<button type="button" class="list-row" style="border-color:color-mix(in srgb, var(--claimed) 45%, var(--border))" data-open-item="${esc(it.uid)}">
                      <div>
                        <div class="list-row-title">${bugBadgesHtml(it)} <span class="pill pill-mono">${esc(it.id)}</span> ${esc(it.title)}</div>
                        <div class="list-row-meta">${esc(it.epic_id)} · Claimed by <strong>${esc(it.claimed_by)}</strong> · Click to add follow-on or queue inbox note</div>
                      </div>
                      <span class="pill pill-claimed">Claimed</span>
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
                <span>Cross-Session Presence &amp; Message Board</span>
                <span class="toolbar-group">
                  <span class="pill">${pres.length} active · ${res.length} lock${res.length === 1 ? "" : "s"} · ${msgs.length} msg${msgs.length === 1 ? "" : "s"}</span>
                  <button type="button" class="btn btn-sm" data-kpi-jump="board">Open Board &amp; Presence →</button>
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
                              <div class="list-row-meta">${esc(m.ts)}${m.card ? " · " + esc(m.card) : ""}${m.from_host ? " · " + esc(m.from_host) : ""}${m.reply_to ? " · reply" : ""}</div>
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
        activeRadarEpics.length
          ? `<h2 class="section-heading">
              <span>Active Epics Radar</span>
              <button type="button" class="btn btn-sm" data-kpi-jump="epics">All ${c.epics || 0} Epics</button>
            </h2>
            <div class="radar-grid">
              ${activeRadarEpics
                .map((e) => {
                  const st = e.status_summary || {};
                  const tot = st.total || 0;
                  const done = (st.done || 0) + (st.moved || 0);
                  const pct = tot ? Math.round((done / tot) * 100) : 0;
                  const hasClaimed = (st.in_progress || 0) > 0;
                  return `<div class="radar-card ${hasClaimed ? "has-claimed" : ""}">
                    <div class="radar-card-head">
                      <span class="k-card-meta">
                        <span class="pill pill-mono">${esc(e.id)}</span>
                        ${hasClaimed ? `<span class="pill pill-claimed"><span class="pulse-dot"></span> ${st.in_progress} active</span>` : `<span class="pill ${pillClass(e.health)}">${esc(e.health)}</span>`}
                        ${st.open_bugs ? `<span class="pill pill-bug">${st.open_bugs} bug${st.open_bugs === 1 ? "" : "s"}</span>` : ""}
                      </span>
                      <span style="font-size:11.5px;font-weight:700;color:var(--text-secondary)">${done}/${tot} (${pct}%)</span>
                    </div>
                    <div class="radar-card-title">${esc(e.title)}</div>
                    <div class="progress-bar" style="margin-top:0"><div class="progress-fill" style="width:${pct}%"></div></div>
                    <div class="radar-card-actions">
                      <span style="font-size:11px;color:var(--text-muted)">${st.ready || 0} ready${formatTimestamp(e.updated_at) ? " · " + esc(formatTimestamp(e.updated_at)) : ""}</span>
                      <span style="display:flex;gap:5px">
                        <button type="button" class="btn btn-sm" data-jump-epic="${esc(e.id)}">Specs</button>
                        <button type="button" class="btn btn-sm" data-jump-dag="${esc(e.id)}">DAG</button>
                        <button type="button" class="btn btn-sm" data-jump-kanban-epic="${esc(e.id)}">Board</button>
                      </span>
                    </div>
                  </div>`;
                })
                .join("")}
            </div>`
          : ""
      }

      ${
        pendingInbox.length
          ? `<div class="panel" style="border-color:var(--warn);margin-bottom:18px">
              <h2 class="section-heading">Pending Owner Inbox Directives (Queued for Agents) <span class="pill pill-held">${pendingInbox.length}</span></h2>
              <div class="list-stack">
                ${pendingInbox
                  .slice(0, 8)
                  .map(
                    (e) => `<div class="list-row" style="cursor:default">
                      <div>
                        <div class="list-row-title"><span class="pill pill-mono">${esc(e.id)}</span> <span class="pill">${esc(e.kind)}</span> ${esc(e.epic_id)}${e.card ? "/" + esc(e.card) : ""}</div>
                        <div class="list-row-meta">${esc(e.message)} · ${esc(e.created)}</div>
                      </div>
                      ${RUNTIME.writable ? `<button type="button" class="btn btn-sm" data-ack-inbox="${esc(e.epic_id)}|${esc(e.id)}">Ack</button>` : '<span class="pill pill-held">Pending</span>'}
                    </div>`
                  )
                  .join("")}
              </div>
            </div>`
          : ""
      }

      <h2 class="section-heading">Streams (${streams.length})</h2>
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
            ${s.private ? '<span class="pill pill-private">Private</span>' : ""}
            ${s.source_missing ? '<span class="pill pill-danger">Missing source</span>' : ""}
          </div>
          ${s.description ? `<p class="stream-tile-desc">${esc(s.description)}</p>` : ""}
        </button>`
          )
          .join("")}
      </div>

      <div class="overview-columns">
        <div class="panel">
          <h2 class="section-heading">Ready Now <span class="pill pill-ready">${readyItems.length}</span></h2>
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
                <span class="pill pill-ready">Ready</span>
              </button>`
                    )
                    .join("")
                : '<div class="empty-state">No ready cards right now.</div>'
            }
          </div>
        </div>

        <div class="panel">
          <h2 class="section-heading">Awaiting Owner &amp; Follow-Ups <span class="pill">${awaiting.length + overdue.length}</span></h2>
          <div class="list-stack">
            ${
              awaiting.length || overdue.length
                ? [
                    ...awaiting.slice(0, 6).map(
                      (a) => `<button type="button" class="list-row" data-open-item="${esc(a.uid)}">
                        <div>
                          <div class="list-row-title"><span class="pill pill-mono">${esc(a.id)}</span> ${esc(a.title)}</div>
                          <div class="list-row-meta">Awaiting ${esc(a.awaiting)}${a.question ? ": " + esc(a.question) : ""}</div>
                        </div>
                        <span class="pill pill-deferred">Awaiting</span>
                      </button>`
                    ),
                    ...overdue.slice(0, 6).map(
                      (o) => `<button type="button" class="list-row" data-open-item="${esc(o.uid)}">
                        <div>
                          <div class="list-row-title"><span class="pill pill-mono">${esc(o.id)}</span> ${esc(o.title)}</div>
                          <div class="list-row-meta">${esc(o.org || o.epic_id)} · Due ${esc(o.next_due)}</div>
                        </div>
                        <span class="pill ${o.overdue ? "pill-danger" : "pill-deferred"}">${o.overdue ? "Overdue" : "Due Soon"}</span>
                      </button>`
                    ),
                  ].join("")
                : '<div class="empty-state">Nothing awaiting owner or due in the next 7 days.</div>'
            }
          </div>
        </div>

        <div class="panel">
          <h2 class="section-heading">Recent Decisions <span class="pill">${(SNAP.decisions || []).length}</span></h2>
          <div class="list-stack">
            ${
              recentDecisions.length
                ? recentDecisions
                    .map(
                      (d) => `<button type="button" class="list-row" data-open-decision="${esc(d.uid)}">
                <div>
                  <div class="list-row-title"><span class="pill pill-mono">${esc(d.id)}</span> ${esc(d.title)}</div>
                  <div class="list-row-meta">${esc(d.epic_id)}${d.date ? " · " + esc(d.date) : ""}${d.standing ? " · Standing" : ""}</div>
                </div>
              </button>`
                    )
                    .join("")
                : '<div class="empty-state">No recorded decisions yet.</div>'
            }
          </div>
        </div>
      </div>
    `;
  }

  // --- Tab 2: Kanban ---
  function renderKanbanCard(it, priorityTieSet) {
    const tags = (it.tags || []).slice(0, 3);
    const crmMeta = [it.org, it.contact, it.pipeline_stage, it.next_due ? `Due ${it.next_due}` : ""].filter(Boolean);
    const cardClasses = ["k-card"];
    if (it.claimed) cardClasses.push("is-claimed");
    else if (it.hold) cardClasses.push("is-held");
    if (it.is_bug) cardClasses.push("is-bug");
    const canDrag = RUNTIME.writable && it.item_kind === "card" && (it.claimed || ["todo", "deferred", "blocked"].includes(it.status));
    const cardUid = it.uid || `${it.epic_id || ""}/${it.id || ""}`;
    const hasPriorityTie = Boolean(priorityTieSet && priorityTieSet.has(cardUid));

    return `<button type="button" class="${cardClasses.join(" ")}"
      data-open-item="${esc(it.uid)}"
      data-card-uid="${esc(it.uid)}"
      data-card-epic="${esc(it.epic_id)}"
      data-card-id="${esc(it.id)}"
      data-card-claimed="${it.claimed ? "1" : "0"}"
      data-card-claimed-by="${esc(it.claimed_by || "")}"
      ${canDrag ? 'draggable="true"' : ""}>
      <div class="k-card-top">
        <span class="k-card-meta">
          <span class="pill pill-mono">${esc(it.id)}</span>
          ${bugBadgesHtml(it)}
          ${it.priority != null ? `<span class="pill pill-prio">P${esc(it.priority)}</span>` : ""}
          ${hasPriorityTie ? `<span class="pill pill-held" data-priority-tie="1" title="Priority tie: another open todo card in ${esc(it.epic_id)} also shares P${esc(it.priority)}">⚠ Tie P${esc(it.priority)}</span>` : ""}
        </span>
        ${
          it.claimed
            ? `<span class="pill pill-claimed"><span class="pulse-dot"></span> Claimed</span>`
            : `<span class="pill ${pillClass(it.effective_status)}">${esc(statusLabel(it.effective_status))}</span>`
        }
      </div>
      <div class="k-card-title">${esc(it.title)}</div>
      ${it.claimed ? `<div style="font-size:11.5px;color:var(--claimed);font-weight:600;margin-bottom:5px">Locked by ${esc(it.claimed_by)} · Add follow-on instead</div>` : ""}
      ${it.excerpt ? `<p class="k-card-excerpt">${esc(it.excerpt)}</p>` : ""}
      <div class="k-card-meta">
        ${it.epic_id ? `<span class="pill pill-mono">${esc(it.epic_id)}</span>` : ""}
        ${it.hold ? '<span class="pill pill-held">Held</span>' : ""}
        ${it.stale_evidence ? '<span class="pill pill-danger">Stale</span>' : ""}
        ${it.awaiting ? `<span class="pill pill-deferred">Awaiting ${esc(it.awaiting)}</span>` : ""}
        ${it.depends_on && it.depends_on.length ? `<span class="pill">Deps: ${it.depends_on.length}</span>` : ""}
        ${crmMeta.slice(0, 2).map((m) => `<span class="pill">${esc(m)}</span>`).join("")}
        ${tags.map((t) => `<span class="pill">#${esc(t)}</span>`).join("")}
      </div>
    </button>`;
  }

  function sortKanbanItems(list) {
    return (list || []).slice().sort(compareQueueCards);
  }

  function bindKanbanDrag(container) {
    if (!RUNTIME.writable) return;
    let draggedUid = null;
    let draggedEpic = null;

    container.querySelectorAll(".k-card[draggable='true']").forEach((cardEl) => {
      cardEl.addEventListener("dragstart", (ev) => {
        if (cardEl.dataset.cardClaimed === "1") {
          ev.preventDefault();
          showToast(
            `No — ${cardEl.dataset.cardId} is claimed and being worked on by ${cardEl.dataset.cardClaimedBy}. Open it to add a Follow-On Task instead.`,
            "warn"
          );
          return;
        }
        draggedUid = cardEl.dataset.cardUid;
        draggedEpic = cardEl.dataset.cardEpic;
        cardEl.classList.add("is-dragging");
        ev.dataTransfer.effectAllowed = "move";
        ev.dataTransfer.setData("text/plain", draggedUid);
      });

      cardEl.addEventListener("dragend", () => {
        cardEl.classList.remove("is-dragging");
        container.querySelectorAll(".k-card.drag-over").forEach((c) => c.classList.remove("drag-over"));
        draggedUid = null;
        draggedEpic = null;
      });

      cardEl.addEventListener("dragover", (ev) => {
        if (!draggedUid || cardEl.dataset.cardUid === draggedUid) return;
        if (cardEl.dataset.cardEpic !== draggedEpic) return;
        ev.preventDefault();
        cardEl.classList.add("drag-over");
      });

      cardEl.addEventListener("dragleave", () => {
        cardEl.classList.remove("drag-over");
      });

      cardEl.addEventListener("drop", async (ev) => {
        ev.preventDefault();
        cardEl.classList.remove("drag-over");
        if (!draggedUid || cardEl.dataset.cardUid === draggedUid) return;
        if (cardEl.dataset.cardEpic !== draggedEpic) {
          showToast("Drag cards within the same epic to change their `epic.py ready` priority order.", "warn");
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
    });
  }

  function renderKanban() {
    const el = document.getElementById("panel-kanban");
    const streams = SNAP.streams || [];
    const epics = getSortedEpics(SNAP.epics || [], "newest");
    const allItems = SNAP.items || [];
    const priorityTieSet = findPriorityTies(allItems);
    const allTags = Array.from(new Set(allItems.flatMap((i) => i.tags || []))).sort();

    const baseFiltered = allItems.filter((it) => {
      if (state.kanbanStream !== "all" && it.stream_id !== state.kanbanStream) return false;
      if (state.kanbanEpic !== "all" && it.epic_id !== state.kanbanEpic) return false;
      if (state.kanbanTag !== "all" && !(it.tags || []).includes(state.kanbanTag)) return false;
      if (state.kanbanHideDone && ["done", "moved", "dropped"].includes(it.status)) return false;
      if (state.globalQuery) {
        const blob = `${it.id} ${it.title} ${it.epic_id} ${it.stream_title} ${it.excerpt} ${(it.tags || []).join(" ")} ${it.org} ${it.contact} ${it.claimed_by || ""} ${it.is_bug ? "bug " + (it.severity || "") : ""}`;
        if (!matchesQuery(blob, state.globalQuery)) return false;
      }
      return true;
    });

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

    let cols = [];
    if (state.kanbanMode === "stream") {
      const targetStreams =
        state.kanbanStream === "all" ? streams : streams.filter((s) => s.id === state.kanbanStream);
      cols = targetStreams.map((s) => ({
        title: s.title,
        color: s.color,
        items: sortKanbanItems(filtered.filter((it) => it.stream_id === s.id)),
      }));
    } else {
      const statusDefs = [
        { key: "claimed", title: "Claimed (Locked)", color: "#06b6d4" },
        { key: "ready", title: "Ready Now", color: "#059669" },
        { key: "held", title: "On Hold", color: "#f59e0b" },
        { key: "waiting_deps", title: "Waiting on Deps", color: "#64748b" },
        { key: "blocked", title: "Blocked", color: "#dc2626" },
        { key: "deferred", title: "Deferred / Ideas", color: "#d97706" },
        { key: "active", title: "Notes / Watchlist", color: "#7c3aed" },
        { key: "done", title: "Done", color: "#10b981" },
        { key: "moved", title: "Moved / Dropped", color: "#94a3b8" },
      ];
      cols = statusDefs
        .map((d) => ({
          title: d.title,
          color: d.color,
          items: sortKanbanItems(
            filtered.filter((it) =>
              d.key === "moved"
                ? ["moved", "dropped"].includes(it.effective_status)
                : it.effective_status === d.key
            )
          ),
        }))
        .filter((c) => c.items.length > 0 || ["Claimed (Locked)", "Ready Now", "Blocked", "Done"].includes(c.title));
    }

    el.innerHTML = `
      <div class="toolbar">
        <div class="toolbar-group">
          <div class="segmented" role="group" aria-label="Kanban grouping mode">
            <button type="button" data-kmode="stream" aria-pressed="${state.kanbanMode === "stream"}">By Stream</button>
            <button type="button" data-kmode="status" aria-pressed="${state.kanbanMode === "status"}">By Status</button>
          </div>
          <select id="kStreamSel" aria-label="Filter by stream">
            <option value="all">All Streams (${streams.length})</option>
            ${streams.map((s) => `<option value="${esc(s.id)}" ${state.kanbanStream === s.id ? "selected" : ""}>${esc(s.title)} (${s.item_count})</option>`).join("")}
          </select>
          <select id="kEpicSel" aria-label="Filter by epic">
            <option value="all">All Epics (${epics.length})</option>
            ${epics.map((e) => `<option value="${esc(e.id)}" ${state.kanbanEpic === e.id ? "selected" : ""}>${esc(e.id)} — ${esc(e.title.slice(0, 36))}</option>`).join("")}
          </select>
          <select id="kTagSel" aria-label="Filter by tag">
            <option value="all">All Tags</option>
            ${allTags.map((t) => `<option value="${esc(t)}" ${state.kanbanTag === t ? "selected" : ""}>#${esc(t)}</option>`).join("")}
          </select>
        </div>
        <div class="toolbar-group">
          ${RUNTIME.writable ? '<span class="pill pill-writable">Drag unclaimed cards to reprioritize</span>' : ""}
          <label class="checkbox-label">
            <input type="checkbox" id="kHideDone" ${state.kanbanHideDone ? "checked" : ""}> Hide done/closed
          </label>
          <label class="checkbox-label">
            <input type="checkbox" id="kCompactChk" ${state.kanbanCompact ? "checked" : ""}> Compact
          </label>
          <span class="pill">${filtered.length} shown</span>
        </div>
      </div>
      <div class="chip-bar" role="group" aria-label="Quick card filters">
        <button type="button" class="filter-chip" data-kqf="all" aria-pressed="${state.kanbanQuickFilter === "all"}">All (${qfCounts.all})</button>
        <button type="button" class="filter-chip" data-kqf="open" aria-pressed="${state.kanbanQuickFilter === "open"}">Open (${qfCounts.open})</button>
        <button type="button" class="filter-chip" data-kqf="claimed" aria-pressed="${state.kanbanQuickFilter === "claimed"}">Claimed (${qfCounts.claimed})</button>
        <button type="button" class="filter-chip" data-kqf="ready" aria-pressed="${state.kanbanQuickFilter === "ready"}">Ready (${qfCounts.ready})</button>
        <button type="button" class="filter-chip is-bug-chip" data-kqf="bugs" aria-pressed="${state.kanbanQuickFilter === "bugs"}">Bugs (${qfCounts.bugs})</button>
        <button type="button" class="filter-chip" data-kqf="blocked" aria-pressed="${state.kanbanQuickFilter === "blocked"}">Blocked (${qfCounts.blocked})</button>
      </div>
      <div class="kanban-board ${state.kanbanCompact ? "is-compact" : ""}">
        ${
          cols.length
            ? cols
                .map(
                  (col) => `<div class="kanban-col">
            <div class="kanban-col-header" style="--col-color:${esc(col.color)}">
              <span class="kanban-col-title">${esc(col.title)}</span>
              <span class="pill">${col.items.length}</span>
            </div>
            <div class="kanban-col-body">
              ${col.items.length ? col.items.map((it) => renderKanbanCard(it, priorityTieSet)).join("") : '<div class="empty-state">No matching items.</div>'}
            </div>
          </div>`
                )
                .join("")
            : '<div class="empty-state">No columns match the current filters.</div>'
        }
      </div>
    `;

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
    bindKanbanDrag(el);
  }

  // --- Tab 3: Epics & Specs ---
  function renderEpics() {
    const el = document.getElementById("panel-epics");
    const epics = getSortedEpics(
      (SNAP.epics || []).filter((e) => matchesQuery(`${e.id} ${e.title} ${e.scope} ${e.stream_title}`, state.globalQuery)),
      state.epicSort
    );
    if (!epics.length) {
      el.innerHTML = '<div class="panel empty-state">No matching epics found.</div>';
      return;
    }
    if (!state.selectedEpicId || !epics.some((e) => e.id === state.selectedEpicId)) {
      state.selectedEpicId = epics[0].id;
      state.selectedSpecKey = "master";
    }
    const active = epics.find((e) => e.id === state.selectedEpicId) || epics[0];
    const epicCards = (SNAP.items || []).filter((i) => i.epic_id === active.id);
    const epicDecisions = (SNAP.decisions || []).filter((d) => d.epic_id === active.id);

    const specTabs = [];
    if (active.master_doc) {
      specTabs.push({ key: "master", label: `Master: ${active.master_doc.title.slice(0, 32)}`, doc: active.master_doc });
    }
    (active.specs || []).forEach((sp, idx) => {
      specTabs.push({ key: `spec-${idx}`, label: sp.id, doc: sp });
    });
    specTabs.push({ key: "cards", label: `Cards (${epicCards.length})`, doc: null });
    specTabs.push({ key: "decisions", label: `Decisions (${epicDecisions.length})`, doc: null });

    if (!specTabs.some((t) => t.key === state.selectedSpecKey)) {
      state.selectedSpecKey = specTabs[0].key;
    }
    const currentSpecTab = specTabs.find((t) => t.key === state.selectedSpecKey) || specTabs[0];

    let readerHtml = "";
    if (currentSpecTab.doc) {
      const doc = currentSpecTab.doc;
      readerHtml = `
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:10px">
          <code style="font-size:12px">${esc(doc.rel_path)}</code>
          <button type="button" class="btn btn-sm" data-copy-path="${esc(doc.path)}">Copy Path</button>
        </div>
        <div class="md-body">${renderMarkdown(doc.markdown, doc)}</div>
      `;
    } else if (currentSpecTab.key === "cards") {
      readerHtml = epicCards.length
        ? `<table class="data-table">
            <thead><tr><th>ID</th><th>Title</th><th>Stage</th><th>Status</th><th>Owner / Lock</th></tr></thead>
            <tbody>
              ${epicCards
                .map(
                  (c) => `<tr style="cursor:pointer" data-open-item="${esc(c.uid)}">
                <td><span class="pill pill-mono">${esc(c.id)}</span> ${c.priority != null ? `<span class="pill pill-prio">P${esc(c.priority)}</span>` : ""}</td>
                <td><strong>${esc(c.title)}</strong></td>
                <td>${esc(c.stage)}</td>
                <td>${c.claimed ? `<span class="pill pill-claimed"><span class="pulse-dot"></span> Claimed</span>` : `<span class="pill ${pillClass(c.effective_status)}">${esc(statusLabel(c.effective_status))}</span>`}</td>
                <td>${c.claimed ? esc(c.claimed_by) : esc(c.owner || "—")}${c.depends_on.length ? ` · ${c.depends_on.length} dep(s)` : ""}</td>
              </tr>`
                )
                .join("")}
            </tbody>
          </table>`
        : '<div class="empty-state">No cards in this epic.</div>';
    } else {
      readerHtml = epicDecisions.length
        ? `<div class="list-stack">${epicDecisions
            .map(
              (d) => `<button type="button" class="list-row" data-open-decision="${esc(d.uid)}">
            <div>
              <div class="list-row-title"><span class="pill pill-mono">${esc(d.id)}</span> ${esc(d.title)}</div>
              <div class="list-row-meta">${esc(d.summary)}</div>
            </div>
            ${d.standing ? '<span class="pill pill-ready">Standing</span>' : ""}
          </button>`
            )
            .join("")}</div>`
        : '<div class="empty-state">No decisions recorded in this epic.</div>';
    }

    el.innerHTML = `
      <div class="split-explorer">
        <aside class="epic-sidebar" aria-label="Epics list">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:6px;margin-bottom:6px">
            <span style="font-size:11px;font-weight:600;color:var(--text-muted)">${epics.length} epics</span>
            <select id="epicSortSel" aria-label="Sort epics" style="font-size:12px;padding:4px 8px;border-radius:var(--radius-sm);border:1px solid var(--border-strong);background:var(--bg-surface);color:var(--text-primary)">
              <option value="newest" ${state.epicSort === "newest" || state.epicSort === "num_desc" ? "selected" : ""}>Newest first (Epic # High → Low)</option>
              <option value="oldest" ${state.epicSort === "oldest" || state.epicSort === "num_asc" ? "selected" : ""}>Oldest first (Epic # Low → High)</option>
              <option value="updated" ${state.epicSort === "updated" ? "selected" : ""}>Recently updated</option>
              <option value="active" ${state.epicSort === "active" ? "selected" : ""}>Active / Attention first</option>
            </select>
          </div>
          ${epics
            .map((e) => {
              const tot = e.status_summary.total || 0;
              const done = (e.status_summary.done || 0) + (e.status_summary.moved || 0);
              const pct = tot ? Math.round((done / tot) * 100) : 0;
              const shortDate = state.epicSort === "updated"
                ? formatTimestamp(e.updated_at || e.last_checkpoint || "")
                : String(e.updated_at || e.last_checkpoint || "").slice(0, 10);
              return `<button type="button" class="epic-nav-item ${e.id === active.id ? "active" : ""}" data-select-epic="${esc(e.id)}">
                <div style="display:flex;justify-content:space-between;align-items:center;gap:6px">
                  <span class="pill pill-mono">${esc(e.id)}</span>
                  <span class="pill ${pillClass(e.health)}">${esc(e.health)}</span>
                </div>
                <div style="font-weight:600;font-size:13px;margin-top:4px">${esc(e.title)}</div>
                <div style="font-size:11px;color:var(--text-secondary);margin-top:2px">
                  ${esc(e.stream_title)} · ${done}/${tot} done · ${(e.specs || []).length + (e.master_doc ? 1 : 0)} specs${shortDate ? " · " + esc(shortDate) : ""}
                </div>
                <div class="progress-bar"><div class="progress-fill" style="width:${pct}%"></div></div>
              </button>`;
            })
            .join("")}
        </aside>
        <div class="panel">
          <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap">
            <div>
              <div class="k-card-meta" style="margin-bottom:6px">
                <span class="pill pill-mono">${esc(active.id)}</span>
                <span class="pill ${pillClass(active.health)}">${esc(active.health)}</span>
                <span class="pill">${esc(active.stream_title)}</span>
                ${active.private ? '<span class="pill pill-private">Private</span>' : ""}
                ${active.last_checkpoint ? `<span class="pill">Checkpoint: ${esc(active.last_checkpoint)}</span>` : ""}
              </div>
              <h2 style="margin:0 0 6px;font-size:19px">${esc(active.title)}</h2>
              ${active.scope ? `<p style="margin:0;color:var(--text-secondary);font-size:13px">${esc(active.scope)}</p>` : ""}
            </div>
            <div class="toolbar-group">
              <button type="button" class="btn btn-sm" data-jump-dag="${esc(active.id)}">View DAG</button>
              <button type="button" class="btn btn-sm" data-jump-kanban-epic="${esc(active.id)}">Open in Kanban</button>
            </div>
          </div>

          <div class="spec-pills">
            ${specTabs
              .map(
                (t) => `<button type="button" class="spec-pill ${t.key === currentSpecTab.key ? "active" : ""}" data-select-spec="${esc(t.key)}">${esc(t.label)}</button>`
              )
              .join("")}
          </div>
          <div>${readerHtml}</div>
        </div>
      </div>
    `;

    const epicSortSel = document.getElementById("epicSortSel");
    if (epicSortSel) {
      epicSortSel.addEventListener("change", (e) => {
        state.epicSort = e.target.value;
        renderEpics();
      });
    }
    el.querySelectorAll("[data-select-epic]").forEach((b) =>
      b.addEventListener("click", () => {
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
  }

  // --- Tab 4: Interactive Dependency Graph (DAG) ---
  function renderDag() {
    stopDagRuntime();
    const el = document.getElementById("panel-dag");
    const sortedEpics = getSortedEpics(SNAP.epics || [], "newest");
    const epicById = new Map(sortedEpics.map((e) => [e.id, e]));
    const allNodes = (SNAP.dag && SNAP.dag.nodes) || [];
    const allEdges = (SNAP.dag && SNAP.dag.edges) || [];

    const edgeEpics = new Set(allEdges.filter((e) => e.rel === "depends_on").map((e) => e.from.split("/")[0]));
    const latestEpicObj =
      sortedEpics.find((e) => edgeEpics.has(e.id)) ||
      sortedEpics[0] ||
      null;
    const latestEpicId = latestEpicObj ? latestEpicObj.id : "all";

    if (state.dagEpic === null) {
      if (allNodes.length <= 24) {
        state.dagEpic = "all";
      } else {
        state.dagEpic = latestEpicId;
      }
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
          <text x="${cb.x + cb.w - 14}" y="${cb.y + 23}" text-anchor="end" font-family="var(--font-mono)" font-size="10.5" fill="var(--text-muted)">${cb.count} cards</text>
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
          ? `${bugTag}Claimed · ${n.claimed_by || "agent"}`
          : `${bugTag}${statusLabel(n.effective_status)}${n.critical_path ? " · Critical Path" : ""}`;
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
      ? nodes
          .map((n) => {
            const p = pos.get(n.uid);
            if (!p) return "";
            return `<rect x="${p.x}" y="${p.y}" width="${NODE_W}" height="${NODE_H}" rx="12" fill="${statusColor(n.effective_status)}" opacity="0.85" />`;
          })
          .join("")
      : "";

    el.innerHTML = `
      <div class="toolbar">
        <div class="toolbar-group">
          <div class="segmented" role="group" aria-label="Quick DAG scope">
            <button type="button" id="dagQuickAll" aria-pressed="${state.dagEpic === "all"}">All Epics</button>
            <button type="button" id="dagQuickLatest" aria-pressed="${state.dagEpic === latestEpicId}" title="Jump to most recent epic (${esc(latestEpicId)})">Latest Epic</button>
          </div>
          <select id="dagEpicSel" aria-label="Select epic for DAG" style="max-width:380px">
            <option value="all" ${state.dagEpic === "all" ? "selected" : ""}>All Epics (${allNodes.length} cards)</option>
            ${sortedEpics
              .map((e) => {
                const marker = e.health === "active" || e.health === "attention" ? "● " : e.health === "complete" ? "✓ " : "";
                return `<option value="${esc(e.id)}" ${state.dagEpic === e.id ? "selected" : ""}>${marker}${esc(e.id)} — ${esc(e.title.slice(0, 44))}</option>`;
              })
              .join("")}
          </select>
          ${
            state.dagEpic === "all" && uniqueEpics.length > 1
              ? `<div class="segmented" role="group" aria-label="All-epics DAG layout">
                  <button type="button" data-dag-layout="cluster" aria-pressed="${state.dagLayout === "cluster"}">Group by Epic</button>
                  <button type="button" data-dag-layout="flat" aria-pressed="${state.dagLayout === "flat"}">Flat Depth</button>
                </div>`
              : ""
          }
          <label class="checkbox-label">
            <input type="checkbox" id="dagCritChk" ${state.dagHighlightCritical ? "checked" : ""}> Highlight critical path
          </label>
          <label class="checkbox-label">
            <input type="checkbox" id="dagRelChk" ${state.dagShowRelated ? "checked" : ""}> Show cross-epic / related
          </label>
        </div>
        <div class="toolbar-group">
          <button type="button" class="btn btn-sm" id="dagZoomOut" aria-label="Zoom out" title="Zoom out (-)">−</button>
          <span class="pill pill-mono" id="dagZoomVal" style="min-width:52px;justify-content:center">${Math.round((state.dagZoom || 1) * 100)}%</span>
          <button type="button" class="btn btn-sm" id="dagZoomIn" aria-label="Zoom in" title="Zoom in (+)">+</button>
          <button type="button" class="btn btn-sm" id="dagFit" title="Fit entire graph in view (0)">Fit</button>
          <button type="button" class="btn btn-sm" id="dagReset" title="Reset to 100% (1)">100%</button>
        </div>
      </div>

      <div class="dag-stage" id="dagStage" tabindex="0" aria-label="Dependency graph canvas. Drag or scroll to pan, Ctrl+scroll or pinch to zoom, press 0 to fit.">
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
                  ? `<div class="dag-minimap" id="dagMinimap" title="Click or drag minimap to pan">
                      <svg viewBox="0 0 ${maxW} ${maxH}" preserveAspectRatio="xMidYMid meet">
                        ${minimapRects}
                        <rect id="dagMinimapVp" x="0" y="0" width="${maxW}" height="${maxH}" fill="color-mix(in srgb, var(--accent) 18%, transparent)" stroke="var(--accent)" stroke-width="${Math.max(10, Math.round(Math.max(maxW, maxH) * 0.006))}" />
                      </svg>
                    </div>`
                  : ""
              }
              <div class="dag-hint-chip">Drag &amp; flick to glide · Scroll to pan · Ctrl/⌘+scroll to zoom · 0 to fit</div>`
            : '<div class="empty-state">No cards match this DAG view.</div>'
        }
      </div>

      <div class="dag-legend">
        <span><span class="legend-dot" style="background:#06b6d4"></span>Claimed (Locked)</span>
        <span><span class="legend-dot" style="background:#059669"></span>Ready</span>
        <span><span class="legend-dot" style="background:#f59e0b"></span>Held / Critical Path</span>
        <span><span class="legend-dot" style="background:#dc2626"></span>Blocked</span>
        <span><span class="legend-dot" style="background:#10b981"></span>Done</span>
        <span><span class="legend-dot" style="background:#9333ea"></span>Moved To</span>
        <span style="margin-left:auto">${nodes.length} nodes · ${edges.length} edges${useClusterLayout ? " · Click any epic title to focus it" : ""}</span>
      </div>
    `;

    document.getElementById("dagEpicSel").addEventListener("change", (e) => {
      state.dagEpic = e.target.value;
      state.dagZoom = null;
      renderDag();
    });
    const dagQuickAll = document.getElementById("dagQuickAll");
    if (dagQuickAll) {
      dagQuickAll.addEventListener("click", () => {
        state.dagEpic = "all";
        state.dagZoom = null;
        renderDag();
      });
    }
    const dagQuickLatest = document.getElementById("dagQuickLatest");
    if (dagQuickLatest) {
      dagQuickLatest.addEventListener("click", () => {
        state.dagEpic = latestEpicId;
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

    const stopGlide = () => {
      if (glideRaf != null) {
        cancelAnimationFrame(glideRaf);
        glideRaf = null;
      }
    };

    const getStageSize = () => ({
      w: Math.max(320, stage.clientWidth || 1100),
      h: Math.max(320, stage.clientHeight || 620),
    });

    const syncSvgViewBox = () => {
      const { w, h } = getStageSize();
      svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
      return { w, h };
    };

    const updateMinimap = () => {
      const vpRect = document.getElementById("dagMinimapVp");
      if (!vpRect) return;
      const { w, h } = getStageSize();
      const z = state.dagZoom || 1;
      const vx = -state.dagPanX / z;
      const vy = -state.dagPanY / z;
      const vw = w / z;
      const vh = h / z;
      vpRect.setAttribute("x", String(vx));
      vpRect.setAttribute("y", String(vy));
      vpRect.setAttribute("width", String(vw));
      vpRect.setAttribute("height", String(vh));
    };

    const applyTransform = () => {
      const vp = document.getElementById("dagViewport");
      if (vp) vp.setAttribute("transform", `translate(${state.dagPanX.toFixed(1)},${state.dagPanY.toFixed(1)}) scale(${state.dagZoom.toFixed(4)})`);
      const zv = document.getElementById("dagZoomVal");
      if (zv) zv.textContent = `${Math.max(1, Math.round(state.dagZoom * 100))}%`;
      updateMinimap();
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
      applyTransform();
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
        applyTransform();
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

    // Hover highlight for connected upstream/downstream edges & neighbor nodes
    const neighborsByUid = new Map();
    edges.forEach((e) => {
      if (!neighborsByUid.has(e.from)) neighborsByUid.set(e.from, new Set());
      if (!neighborsByUid.has(e.to)) neighborsByUid.set(e.to, new Set());
      neighborsByUid.get(e.from).add(e.to);
      neighborsByUid.get(e.to).add(e.from);
    });
    const clearHover = () => {
      stage.classList.remove("has-hover");
      stage.querySelectorAll(".is-connected").forEach((node) => node.classList.remove("is-connected"));
    };
    stage.querySelectorAll(".dag-node").forEach((nodeEl) => {
      nodeEl.addEventListener("pointerenter", () => {
        if (dragging) return;
        const uid = nodeEl.dataset.dagUid;
        clearHover();
        stage.classList.add("has-hover");
        nodeEl.classList.add("is-connected");
        const nbrs = neighborsByUid.get(uid) || new Set();
        nbrs.forEach((nuid) => {
          const other = stage.querySelector(`.dag-node[data-dag-uid="${CSS.escape(nuid)}"]`);
          if (other) other.classList.add("is-connected");
        });
        stage.querySelectorAll(`.dag-edge[data-from="${CSS.escape(uid)}"], .dag-edge[data-to="${CSS.escape(uid)}"]`).forEach((edgeEl) => {
          edgeEl.classList.add("is-connected");
        });
      }, { signal: sig });
      nodeEl.addEventListener("pointerleave", () => clearHover(), { signal: sig });
    });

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
  function renderKnowledge() {
    const el = document.getElementById("panel-knowledge");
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

    let detailHtml = '<div class="empty-state">Select a node on the left to explore its connections.</div>';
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
        ? `<button type="button" class="btn btn-primary btn-sm" data-open-item="${esc(selected.item_uid)}">Open Full Record</button>`
        : selected.kind === "decision"
        ? `<button type="button" class="btn btn-primary btn-sm" data-open-decision="${esc(selected.id.replace(/^decision\//, ""))}">Open Decision</button>`
        : selected.kind === "epic"
        ? `<button type="button" class="btn btn-primary btn-sm" data-jump-epic="${esc(selected.id.replace(/^epic\//, ""))}">Open Epic</button>`
        : "";

      detailHtml = `
        <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px;flex-wrap:wrap">
          <div class="k-card-meta">
            <span class="pill pill-mono">${esc(selected.kind)}</span>
            <span class="pill">${esc(selected.status)}</span>
            ${selected.stale ? '<span class="pill pill-danger">Stale</span>' : ""}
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
          <strong>Outgoing (${outgoing.length})</strong>
          <div class="list-stack" style="margin:6px 0 12px">
            ${
              outgoing.length
                ? outgoing
                    .slice(0, 12)
                    .map((e) => {
                      const t = byId.get(e.to);
                      return `<button type="button" class="list-row" data-kg-select="${esc(t.id)}">
                        <span><span class="pill pill-mono">${esc(e.rel)}</span> ${esc(t.label)}</span>
                      </button>`;
                    })
                    .join("")
                : '<span style="color:var(--text-muted)">None</span>'
            }
          </div>
          <strong>Incoming (${incoming.length})</strong>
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
                : '<span style="color:var(--text-muted)">None</span>'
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
          <input type="search" id="kgSearchInput" value="${esc(state.kgQuery)}" placeholder="Search nodes, tags, paths…" style="min-width:240px">
          <select id="kgKindSel" aria-label="Filter by node kind">
            <option value="all">All Kinds (${nodes.length})</option>
            ${kinds.map((k) => `<option value="${esc(k)}" ${state.kgKind === k ? "selected" : ""}>${esc(k)}</option>`).join("")}
          </select>
          <select id="kgStreamSel" aria-label="Filter by stream">
            <option value="all">All Streams</option>
            ${streams.map((s) => `<option value="${esc(s.id)}" ${state.kgStream === s.id ? "selected" : ""}>${esc(s.title)}</option>`).join("")}
          </select>
          <select id="kgSortSel" aria-label="Sort knowledge graph nodes">
            <option value="newest" ${state.kgSort === "newest" ? "selected" : ""}>Newest first (Epic # High → Low)</option>
            <option value="oldest" ${state.kgSort === "oldest" ? "selected" : ""}>Oldest first (Epic # Low → High)</option>
            <option value="updated" ${state.kgSort === "updated" ? "selected" : ""}>Recently updated</option>
            <option value="alpha" ${state.kgSort === "alpha" ? "selected" : ""}>Name (A → Z)</option>
          </select>
          <label class="checkbox-label">
            <input type="checkbox" id="kgStaleChk" ${state.kgStaleOnly ? "checked" : ""}> Stale only
          </label>
        </div>
        <span class="pill">${matched.length} nodes · ${edges.length} edges</span>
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
                ${n.stale ? '<span class="pill pill-danger">Stale</span>' : `<span class="pill">${esc(n.status)}</span>`}
              </button>`;
                    })
                    .join("") +
                  (remainingNodes > 0
                    ? `<button type="button" class="btn btn-sm kg-load-more" id="kgLoadMoreBtn">Show more (${remainingNodes} remaining)</button>`
                    : "")
                : '<div class="empty-state">No knowledge graph nodes match your query.</div>'
            }
          </div>
        </div>
        <div class="panel">${detailHtml}</div>
      </div>
    `;

    const kgInput = document.getElementById("kgSearchInput");
    kgInput.addEventListener("input", (e) => {
      state.kgQuery = e.target.value;
      state.kgLimit = 120;
      renderKnowledge();
      const refreshed = document.getElementById("kgSearchInput");
      if (refreshed) {
        refreshed.focus();
        refreshed.setSelectionRange(refreshed.value.length, refreshed.value.length);
      }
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

  // --- Tab 6: Decisions & Evidence Audit ---
  function renderAudit() {
    const el = document.getElementById("panel-audit");
    const q = (state.auditQuery || state.globalQuery || "").trim();
    const decisions = (SNAP.decisions || [])
      .filter((d) => matchesQuery(`${d.id} ${d.title} ${d.epic_id} ${d.summary}`, q))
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
      .filter((a) => !q || matchesQuery(`${a.uid} ${a.id} ${a.title} ${a.epic_id} ${a.question || ""}`, q));
    const followupsAll = ((SNAP.audit && SNAP.audit.overdue_ledger) || [])
      .filter((o) => !q || matchesQuery(`${o.uid} ${o.id} ${o.title} ${o.org || ""} ${o.contact || ""} ${o.epic_id || ""}`, q));
    const followupsOverdue = followupsAll.filter((o) => Boolean(o.overdue));
    const followupsUpcoming = followupsAll.filter((o) => !o.overdue);
    const inbox = SNAP.owner_inbox || [];
    const errors = (SNAP.audit && SNAP.audit.parse_errors) || [];

    const activeQueueView =
      state.auditQueueView ||
      (stale.length ? "stale" : followupsAll.length ? "all_followups" : awaiting.length ? "awaiting" : "all_followups");

    let queueRowsHtml = "";
    if (activeQueueView === "stale") {
      queueRowsHtml = stale.length
        ? stale
            .map(
              (s) => `<button type="button" class="list-row" ${s.kind === "card" ? `data-open-item="${esc(s.uid)}"` : ""}>
                <div>
                  <div class="list-row-title"><span class="pill pill-mono">${esc(s.uid)}</span> ${esc(s.title)}</div>
                  <div class="list-row-meta">${esc((s.reasons || []).join("; "))}</div>
                </div>
                <span class="pill pill-danger">Needs Review</span>
              </button>`
            )
            .join("")
        : '<div class="empty-state">All indexed evidence references and claim bindings are current.</div>';
    } else if (activeQueueView === "awaiting") {
      queueRowsHtml = awaiting.length
        ? awaiting
            .map(
              (a) => `<button type="button" class="list-row" data-open-item="${esc(a.uid)}">
                <div>
                  <div class="list-row-title"><span class="pill pill-mono">${esc(a.id)}</span> ${esc(a.title)}</div>
                  <div class="list-row-meta">${esc(a.epic_id)}${a.question ? " · " + esc(a.question) : ""}</div>
                </div>
                <span class="pill pill-held">Awaiting Owner</span>
              </button>`
            )
            .join("")
        : '<div class="empty-state">No cards are currently awaiting owner input.</div>';
    } else {
      const fList =
        activeQueueView === "overdue"
          ? followupsOverdue
          : activeQueueView === "upcoming"
          ? followupsUpcoming
          : followupsAll;
      queueRowsHtml = fList.length
        ? fList
            .map(
              (o) => `<button type="button" class="list-row" data-open-item="${esc(o.uid)}">
                <div>
                  <div class="list-row-title"><span class="pill pill-mono">${esc(o.id)}</span> ${esc(o.title)}</div>
                  <div class="list-row-meta">${esc(o.org || o.epic_id)}${o.contact ? " · " + esc(o.contact) : ""} · Due ${esc(o.next_due)}</div>
                </div>
                <span class="pill ${o.overdue ? "pill-danger" : "pill-deferred"}">${o.overdue ? "Overdue" : "Due ≤7d"}</span>
              </button>`
            )
            .join("")
        : `<div class="empty-state">${
            activeQueueView === "overdue"
              ? "No overdue follow-ups."
              : activeQueueView === "upcoming"
              ? "No upcoming follow-ups due within 7 days."
              : "No overdue or upcoming follow-ups due within 7 days."
          }</div>`;
    }

    el.innerHTML = `
      <div class="toolbar">
        <div class="toolbar-group">
          <input type="search" id="auditSearch" value="${esc(state.auditQuery)}" placeholder="Filter decisions, epics, text…" style="min-width:240px">
          <select id="auditSortSel" aria-label="Sort decisions">
            <option value="newest" ${state.auditSort === "newest" ? "selected" : ""}>Newest first</option>
            <option value="oldest" ${state.auditSort === "oldest" ? "selected" : ""}>Oldest first</option>
            <option value="epic" ${state.auditSort === "epic" ? "selected" : ""}>By Epic (newest)</option>
            <option value="standing" ${state.auditSort === "standing" ? "selected" : ""}>Standing first</option>
          </select>
        </div>
        <div class="toolbar-group">
          <span class="pill">${decisions.length} decisions</span>
          <button type="button" class="pill ${stale.length ? "pill-danger" : "pill-ready"}" data-audit-qview="stale" style="cursor:pointer">${stale.length} stale evidence</button>
          <button type="button" class="pill" data-audit-qview="awaiting" style="cursor:pointer">${awaiting.length} awaiting owner</button>
          <span class="pill">${inbox.filter((e) => e.status === "pending").length} pending inbox</span>
          <span class="pill">${errors.length} parse errors</span>
        </div>
      </div>

      ${
        errors.length
          ? `<div class="panel" style="border-color:var(--danger);margin-bottom:16px">
              <h2 class="section-heading" style="color:var(--danger)">Parse &amp; Stream Warnings (${errors.length})</h2>
              <ul>${errors.map((err) => `<li><code>${esc(err)}</code></li>`).join("")}</ul>
            </div>`
          : ""
      }

      ${
        inbox.length
          ? `<div class="panel" style="margin-bottom:16px">
              <h2 class="section-heading">Owner Inbox Directives (_eos/OWNER_INBOX.md) <span class="pill">${inbox.length}</span></h2>
              <div class="list-stack">
                ${inbox
                  .map(
                    (e) => `<div class="list-row" style="cursor:default">
                      <div>
                        <div class="list-row-title">
                          <span class="pill pill-mono">${esc(e.id)}</span>
                          <span class="pill ${e.status === "pending" ? "pill-held" : "pill-done"}">${esc(e.status)}</span>
                          <span class="pill">${esc(e.kind)}</span>
                          ${esc(e.epic_id)}${e.card ? "/" + esc(e.card) : ""}
                        </div>
                        <div class="list-row-meta">${esc(e.message)} · ${esc(e.created)}${e.acked_by ? " · Acked by " + esc(e.acked_by) : ""}</div>
                      </div>
                      ${
                        RUNTIME.writable && e.status === "pending"
                          ? `<button type="button" class="btn btn-sm" data-ack-inbox="${esc(e.epic_id)}|${esc(e.id)}">Ack</button>`
                          : ""
                      }
                    </div>`
                  )
                  .join("")}
              </div>
            </div>`
          : ""
      }

      <div class="panel" style="margin-bottom:16px">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;margin-bottom:10px">
          <h2 class="section-heading" style="margin:0">Follow-Ups &amp; Audit Queue</h2>
          <div class="segmented" role="group" aria-label="Filter follow-ups and audit queue">
            <button type="button" data-audit-qview="all_followups" aria-pressed="${activeQueueView === "all_followups"}">All Follow-Ups (${followupsAll.length})</button>
            <button type="button" data-audit-qview="overdue" aria-pressed="${activeQueueView === "overdue"}">Overdue (${followupsOverdue.length})</button>
            <button type="button" data-audit-qview="upcoming" aria-pressed="${activeQueueView === "upcoming"}">Upcoming ≤7d (${followupsUpcoming.length})</button>
            <button type="button" data-audit-qview="awaiting" aria-pressed="${activeQueueView === "awaiting"}">Awaiting Owner (${awaiting.length})</button>
            <button type="button" data-audit-qview="stale" aria-pressed="${activeQueueView === "stale"}">Stale Evidence (${stale.length})</button>
          </div>
        </div>
        <div class="list-stack audit-scroll-list">
          ${queueRowsHtml}
        </div>
      </div>

      <div class="panel">
        <h2 class="section-heading">Append-Only Decisions Ledger (${decisions.length})</h2>
        ${
          decisions.length
            ? `<table class="data-table">
                <thead><tr><th>ID</th><th>Epic</th><th>Title &amp; Summary</th><th>Flags / Links</th></tr></thead>
                <tbody>
                  ${decisions
                    .map(
                      (d) => `<tr style="cursor:pointer" data-open-decision="${esc(d.uid)}">
                    <td>
                      <span class="pill pill-mono">${esc(d.id)}</span>
                      ${d.date ? `<div style="font-size:11px;color:var(--text-muted);margin-top:3px">${esc(d.date)}</div>` : ""}
                    </td>
                    <td><span class="pill pill-mono">${esc(d.epic_id)}</span></td>
                    <td><strong>${esc(d.title)}</strong><div style="font-size:12px;color:var(--text-secondary)">${esc(d.summary)}</div></td>
                    <td>
                      ${d.standing ? '<span class="pill pill-ready">Standing</span> ' : ""}
                      ${d.supersedes.length ? `<span class="pill">Supersedes ${esc(d.supersedes.join(", "))}</span> ` : ""}
                      ${d.cited_by.length ? `<span class="pill">Cited by ${d.cited_by.length}</span>` : ""}
                    </td>
                  </tr>`
                    )
                    .join("")}
                </tbody>
              </table>`
            : '<div class="empty-state">No decisions match the filter.</div>'
        }
      </div>
    `;

    const aInput = document.getElementById("auditSearch");
    aInput.addEventListener("input", (e) => {
      state.auditQuery = e.target.value;
      renderAudit();
      const refreshed = document.getElementById("auditSearch");
      if (refreshed) {
        refreshed.focus();
        refreshed.setSelectionRange(refreshed.value.length, refreshed.value.length);
      }
    });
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
        renderAudit();
      });
    });
  }

  // --- Model & Provider Settings Modal ---
  async function openSettingsModal() {
    if (!RUNTIME.settings_api) {
      showToast("Settings require the live server (`eos/epic.py site serve`).", "warn");
      return;
    }
    try {
      const res = await fetch(RUNTIME.settings_api, { cache: "no-store" });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      state.chatSettings = await res.json();
    } catch (err) {
      showToast("Could not load EOS settings.", "error");
      return;
    }

    const s = state.chatSettings;
    const providers = s.providers || [];
    document.getElementById("inspectorBadges").innerHTML = `
      <span class="pill pill-mono">Dashboard Assistant Settings</span>
      <span class="pill">${esc(s.source === "repo" ? "Per-Repo Override" : s.source === "global" ? "Global Default" : s.source === "env" ? "Env Override" : "Default ($0 Local)")}</span>
    `;
    document.getElementById("inspectorTitle").textContent = "EOS Chat Model & Context Settings";
    document.getElementById("inspectorBody").innerHTML = `
      <div class="settings-note">
        <strong>Core EOS is 100% model-agnostic and zero-overhead:</strong> your AI IDE or agent
        (Antigravity, Grok Build (formerly Cursor), Claude Code, Codex) always uses its own model directly with <code>eos/epic.py</code>.
        These settings configure <em>only</em> this optional browser Assistant drawer.
      </div>

      <form id="eosSettingsForm" class="inline-form">
        <label style="font-size:12px;font-weight:600">Provider
          <select name="provider" id="settingsProviderSelect">
            ${providers.map((p) => `<option value="${esc(p.id)}" ${p.id === s.provider ? "selected" : ""}>${esc(p.label)}</option>`).join("")}
          </select>
        </label>
        <div id="settingsProviderHint" style="font-size:12px;color:var(--text-secondary)"></div>

        <label style="font-size:12px;font-weight:600">Model ID
          <input type="text" name="model" id="settingsModelInput" value="${esc(s.model || "")}" placeholder="e.g. qwen2.5:14b, openai/gpt-4.1-mini, claude-sonnet-4-20250514">
        </label>

        <div id="localDetectRow" style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
          <button type="button" id="detectModelsBtn" class="btn btn-sm">Detect Local Models</button>
          <span id="detectModelsStatus" style="font-size:11.5px;color:var(--text-secondary)"></span>
        </div>
        <div id="detectedModelsPills" class="detected-models-row"></div>

        <label style="font-size:12px;font-weight:600">Base URL <span style="font-weight:400;color:var(--text-muted)">(blank for Local Deterministic)</span>
          <input type="text" name="base_url" id="settingsBaseUrlInput" value="${esc(s.base_url || "")}" placeholder="http://127.0.0.1:11434/v1 or https://openrouter.ai/api/v1">
        </label>

        <label style="font-size:12px;font-weight:600">API Key Environment Variable Name <span style="font-weight:400;color:var(--text-muted)">(never enter a raw secret here)</span>
          <input type="text" name="api_key_env" id="settingsKeyEnvInput" value="${esc(s.api_key_env || "")}" placeholder="e.g. OPENROUTER_API_KEY, OPENAI_API_KEY, ANTHROPIC_API_KEY, GEMINI_API_KEY">
        </label>
        <div id="settingsKeyBadge" style="font-size:12px">
          ${
            !s.requires_key
              ? '<span class="pill pill-ready">No API key required</span>'
              : s.api_key_present
              ? `<span class="pill pill-ready">✓ ${esc(s.api_key_env)} detected in shell environment</span>`
              : `<span class="pill pill-held">Set export ${esc(s.api_key_env || "API_KEY")}=... before starting epic.py site serve</span>`
          }
        </div>

        <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px">
          <label style="font-size:12px;font-weight:600">Soft Context Budget (tokens/phase)
            <input type="number" name="context_budget_tokens" min="4000" max="128000" step="1000" value="${esc(s.context_budget_tokens || 16000)}">
          </label>
          <label style="font-size:12px;font-weight:600">Auto-Rollover Threshold (%)
            <input type="number" name="auto_rollover_pct" min="50" max="95" step="5" value="${esc(Math.round((s.auto_rollover_ratio || 0.8) * 100))}">
          </label>
        </div>

        <label style="font-size:12px;font-weight:600">Save Scope
          <select name="scope">
            <option value="global" ${s.source !== "repo" ? "selected" : ""}>Global Default (~/.eos/settings.json — all EOS repos)</option>
            <option value="repo" ${s.source === "repo" ? "selected" : ""}>This Repo Only (.eos-chat/settings.json — gitignored)</option>
            ${s.has_repo_override ? '<option value="clear_repo">Clear Repo Override (fall back to Global Default)</option>' : ""}
          </select>
        </label>

        <div style="display:flex;gap:8px;justify-content:flex-end;margin-top:4px">
          <button type="submit" class="btn btn-primary btn-sm">Save Settings</button>
        </div>
      </form>

      <div style="font-size:11.5px;color:var(--text-muted);margin-top:8px">
        Rolling chat phases and summaries are stored locally in gitignored <code>.eos-chat/sessions/</code>.
        Raw API keys are never written to disk—EOS reads them at runtime from your shell environment variable.
      </div>
    `;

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

    document.getElementById("detectModelsBtn").addEventListener("click", async () => {
      const st = document.getElementById("detectModelsStatus");
      const pills = document.getElementById("detectedModelsPills");
      st.textContent = "Checking local server…";
      pills.innerHTML = "";
      try {
        const res = await fetch(`${RUNTIME.detect_models_api}?base_url=${encodeURIComponent(baseInput.value.trim())}`, { cache: "no-store" });
        const data = await res.json();
        if (!data.ok || !data.models || !data.models.length) {
          st.textContent = data.error || "No models reported by local server.";
          return;
        }
        st.textContent = `Found ${data.models.length} local model(s) — click one to select:`;
        pills.innerHTML = data.models
          .map((m) => `<button type="button" class="btn btn-sm" data-pick-model="${esc(m)}">${esc(m)}</button>`)
          .join("");
        pills.querySelectorAll("[data-pick-model]").forEach((btn) => {
          btn.addEventListener("click", () => {
            modelInput.value = btn.dataset.pickModel;
          });
        });
      } catch (e) {
        st.textContent = "Could not query local model endpoint.";
      }
    });

    document.getElementById("eosSettingsForm").addEventListener("submit", async (ev) => {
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
          showToast(data.message || data.error || "Failed to save settings", "error");
          return;
        }
        state.chatSettings = data.settings;
        showToast(`Saved EOS Assistant settings (${data.settings.provider_label}: ${data.settings.model}).`, "success");
        inspectorDialog.close();
        if (state.chatOpen) {
          await loadChatState(null);
        }
      } catch (e) {
        showToast("Could not reach local settings endpoint.", "error");
      }
    });

    if (!inspectorDialog.open) {
      inspectorDialog.showModal();
    }
    inspectorBody.scrollTop = 0;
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
        showToast(data.message || "Could not start new phase.", "error");
        return;
      }
      if (data.created_new) {
        showToast(`Archived ${data.previous_phase} and started ${data.active_phase}.`, "success");
      } else {
        showToast(`${data.active_phase} is already a fresh phase.`, "info");
      }
      state.chatHistoryOpen = false;
      await loadChatState(null);
    } catch (e) {
      showToast("Could not reach local phase endpoint.", "error");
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
      <input type="search" id="chatHistorySearch" value="${esc(state.chatSearchQuery)}" placeholder="Search across all archived chat phases…">
      ${
        q
          ? `<div style="font-size:11px;font-weight:600;color:var(--text-muted)">Search Results (${hits.length})</div>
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
                 : '<div style="font-size:11.5px;color:var(--text-muted)">No matching archived messages.</div>'
             }`
          : `<div style="font-size:11px;font-weight:600;color:var(--text-muted)">Saved Rolling Phases (${phases.length}) · Stored in .eos-chat/</div>
             ${
               phases
                 .map(
                   (p) => `<button type="button" class="chat-phase-item ${p.id === state.chatSelectedPhase ? "is-active" : ""}" data-open-phase="${esc(p.id)}">
                     <div style="display:flex;justify-content:space-between;gap:6px">
                       <strong>${esc(p.id)} · ${esc(p.title || p.id)}</strong>
                       <span class="pill">${p.sealed_at ? "Archived" : "Active"} · ${p.turn_count || 0}t</span>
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

  function renderChat() {
    const drawer = document.getElementById("chatDrawer");
    drawer.hidden = !state.chatOpen;
    if (!state.chatOpen) return;

    const liveChat = Boolean(RUNTIME.chat_state_api);
    const histBtn = document.getElementById("chatHistoryBtn");
    const newPhaseBtn = document.getElementById("chatNewPhaseBtn");
    const setBtn = document.getElementById("chatSettingsBtn");
    if (histBtn) histBtn.hidden = !liveChat;
    if (newPhaseBtn) newPhaseBtn.hidden = !liveChat;
    if (setBtn) setBtn.hidden = !RUNTIME.settings_api;

    const s = state.chatSettings;
    const providerTxt = s ? `${s.provider === "local" ? "Local ($0)" : `${s.provider}:${s.model}`}` : "Local ($0)";
    const sub = document.getElementById("chatSubtitle");
    sub.textContent = RUNTIME.writable
      ? `${providerTxt} · Control plane active · Claimed cards locked`
      : RUNTIME.chat_api
      ? `${providerTxt} · Read-only Q&A + CLI previews`
      : "Offline static Q&A · Run `eos/epic.py site serve --writable` for live actions";

    const phaseBar = document.getElementById("chatPhaseBar");
    if (phaseBar) {
      if (liveChat && state.chatTokenMeter) {
        const tm = state.chatTokenMeter;
        const effK = (tm.effective_tokens / 1000).toFixed(1);
        const budK = Math.round(tm.budget_tokens / 1000);
        const warnCls = tm.percent >= 70 ? "is-warn" : "";
        phaseBar.hidden = false;
        phaseBar.innerHTML = `
          <span style="display:inline-flex;align-items:center;gap:6px">
            <span class="pill pill-mono">${esc(state.chatSelectedPhase)}</span>
            ${
              state.chatViewingArchive
                ? `<button type="button" class="btn btn-sm" data-open-phase="${esc(state.chatActivePhase)}">Back to ${esc(state.chatActivePhase)}</button>`
                : `<span>${(state.chatPhases || []).length} phase(s)</span>`
            }
          </span>
          <span class="token-meter" title="Auto-rolls into a fresh phase with summary at ${tm.rollover_at_tokens.toLocaleString()} tokens">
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
        ? `Viewing archived ${state.chatSelectedPhase} — return to ${state.chatActivePhase} to chat`
        : "Ask what's claimed/ready, or request a change…";
    }

    const box = document.getElementById("chatMessages");
    const msgsToRender = state.chatMessages.slice();
    if (!msgsToRender.length && !state.chatViewingArchive) {
      const c = (SNAP.meta && SNAP.meta.counts) || {};
      msgsToRender.push({
        role: "assistant",
        text:
          `Hi! I'm grounded in **${(SNAP.meta && SNAP.meta.repo_name) || "this repo"}** ` +
          `(${c.epics || 0} epics, ${c.claimed || 0} claimed, ${c.ready_now || 0} ready).\n\n` +
          `Ask me *"What's claimed right now?"*, *"What's ready next?"*, or request a safe change like *"Add follow-on after S1-02: ..."* or *"Add idea: ..."*.`,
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
                      ? '<span class="pill pill-ready">Applied</span>'
                      : dismissed
                      ? '<span class="pill">Dismissed</span>'
                      : RUNTIME.writable
                      ? `<button type="button" class="btn btn-primary btn-sm" data-approve-proposal="${key}">Approve &amp; Apply</button>
                         <button type="button" class="btn btn-sm" data-dismiss-proposal="${key}">Dismiss</button>`
                      : '<span class="pill">Restart with --writable to apply in 1 click</span>'
                  }
                </div>
              </div>`;
            })
            .join("");
          const fallbackNote = m.fallback_reason
            ? `<div style="margin-top:6px;font-size:11px;color:var(--warn)">Fallback to local engine: ${esc(m.fallback_reason)}</div>`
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
        ? `**${cl.length} claimed card(s):**\n` + cl.slice(0, 8).map((c) => `- \`${c.uid}\` — ${c.title} *(claimed by ${c.claimed_by})*`).join("\n")
        : "No cards are currently claimed.";
    }
    if (low.includes("ready")) {
      const rd = cards.filter((c) => c.effective_status === "ready");
      return rd.length
        ? `**${rd.length} ready card(s):**\n` + rd.slice(0, 8).map((c) => `- \`${c.uid}\` — ${c.title}`).join("\n")
        : "No ready cards right now.";
    }
    const hits = (SNAP.items || []).filter((it) => matchesQuery(`${it.uid} ${it.title} ${it.excerpt} ${(it.tags || []).join(" ")}`, q));
    if (hits.length) {
      return `Found **${hits.length}** matching item(s):\n` + hits.slice(0, 8).map((it) => `- \`${it.uid}\` [${it.stream_title}] — ${it.title}`).join("\n");
    }
    return "Static offline view: run `eos/epic.py site serve --writable` for full agentic chat and 1-click proposals.";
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
        state.chatMessages.push({ role: "assistant", text: `Error: ${data.message || data.error || res.status}`, proposals: [] });
      } else {
        state.chatMessages.push({
          role: "assistant",
          text: data.reply || "Done.",
          proposals: Array.isArray(data.proposals) ? data.proposals : [],
          fallback_reason: data.fallback_reason || "",
        });
        if (data.token_meter) state.chatTokenMeter = data.token_meter;
        if (Array.isArray(data.phases)) state.chatPhases = data.phases;
        if (data.rolled_over && data.active_phase) {
          showToast(`Context budget reached — archived ${data.previous_phase} and rolled into ${data.active_phase}.`, "info");
          await loadChatState(null);
          return;
        }
      }
    } catch (err) {
      state.chatMessages.push({ role: "assistant", text: "Could not reach local EOS chat endpoint.", proposals: [] });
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
      const [epicId, entryId] = ackBtn.dataset.ackInbox.split("|");
      await executeControlAction("ack_inbox", { epic_id: epicId, entry_id: entryId, by: "owner" });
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
      state.selectedEpicId = jumpEpic.dataset.jumpEpic;
      state.selectedSpecKey = "master";
      setTab("epics");
      return;
    }
    const jumpDag = e.target.closest("[data-jump-dag]");
    if (jumpDag) {
      if (inspectorDialog.open) inspectorDialog.close();
      state.dagEpic = jumpDag.dataset.jumpDag;
      state.dagPanX = 16;
      state.dagPanY = 16;
      state.dagZoom = null;
      setTab("dag");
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
    const copyBtn = e.target.closest("[data-copy-path], [data-copy-text]");
    if (copyBtn) {
      const txt = copyBtn.dataset.copyPath || copyBtn.dataset.copyText || "";
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(txt).then(() => {
          if (copyBtn.classList.contains("path-chip")) {
            showToast(`Copied: ${txt}`, "success");
          } else {
            const orig = copyBtn.textContent;
            copyBtn.textContent = "Copied!";
            setTimeout(() => (copyBtn.textContent = orig), 1200);
          }
        });
      }
      return;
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
    if (state.tab === "board") renderBoard();
  }

  async function refreshBoardLive() {
    if (!RUNTIME.board_api || !state.autoRefresh) return;
    if (inspectorDialog && inspectorDialog.open) return;
    try {
      const res = await fetch(RUNTIME.board_api, { cache: "no-store" });
      if (!res.ok) return;
      const nextBoard = await res.json();
      const prevHash = SNAP.board && SNAP.board.board_hash;
      const nextHash = nextBoard && nextBoard.board_hash;
      if (prevHash !== nextHash) {
        SNAP.board = nextBoard;
        updateHeader();
        if (state.tab === "board") renderBoard();
        else if (state.tab === "overview") renderOverview();
      }
    } catch (e) {}
  }

  async function refreshSnapshot(force) {
    if (!LIVE_API) return;
    if (!force && !state.autoRefresh) return;
    if (!force && inspectorDialog && inspectorDialog.open) return;
    try {
      const url = force ? `${LIVE_API}?refresh=1` : LIVE_API;
      const res = await fetch(url, { cache: "no-store" });
      if (!res.ok) return;
      const next = await res.json();
      const prevHash = SNAP.meta && SNAP.meta.snapshot_hash;
      const nextHash = next.meta && next.meta.snapshot_hash;
      const prevBoardHash = SNAP.board && SNAP.board.board_hash;
      const nextBoardHash = next.board && next.board.board_hash;
      if (force || prevHash !== nextHash || prevBoardHash !== nextBoardHash) {
        SNAP = next;
        syncQueueRevsFromSnapshot(SNAP);
        updateHeader();
        renderActiveTab();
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
        { badge: "action", title: "Dependency Graph — All Epics Bird's-Eye Map", sub: "Zoom-to-fit cluster map across all epics", run: () => { state.dagEpic = "all"; state.dagZoom = null; setTab("dag"); } },
        { badge: "action", title: "Filter Open Bugs in Kanban", sub: "Show all open bug cards ordered by severity", run: () => { state.kanbanMode = "status"; state.kanbanQuickFilter = "bugs"; state.kanbanHideDone = true; setTab("kanban"); } },
        { badge: "action", title: "Filter Ready Now in Kanban", sub: "Priority-ordered ready cards across streams", run: () => { state.kanbanMode = "status"; state.kanbanQuickFilter = "ready"; state.kanbanHideDone = true; setTab("kanban"); } },
        { badge: "action", title: "Open EOS Assistant Chat", sub: "Ask what's claimed, ready, or propose safe actions", run: () => { state.chatOpen = true; renderChat(); } },
        { badge: "action", title: "Switch Theme: Light / Dark", sub: "Toggle between light and dark color scheme", run: () => {
          const cur = document.querySelector('meta[name="color-scheme"]')?.content || "system";
          applyTheme(cur === "dark" ? "light" : "dark", true);
        } },
      ];
      if (RUNTIME.writable) {
        actions.unshift({ badge: "bug", title: "Report New Bug (Quick Add)", sub: "Create an atomic BUG-NN card with severity P0–P3", run: () => openQuickAddModal({ defaultKind: "bug" }) });
        actions.push({ badge: "action", title: "Quick Add Idea / Card / Inbox Note", sub: "Capture directly into EOS", run: () => openQuickAddModal({ defaultKind: "idea" }) });
      }
      if (LIVE_API) {
        actions.push({ badge: "action", title: "Refresh Live Snapshot", sub: "Reload latest EOS state from disk", run: () => refreshSnapshot(true) });
      }
      if (hasBoardTab()) {
        actions.push({ badge: "action", title: "Open Board & Presence", sub: "Active cross-IDE sessions, reservations & message stream", run: () => setTab("board") });
      }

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
            sub: `${e.stream_title} · ${e.health} · ${(e.status_summary?.done || 0)}/${(e.status_summary?.total || 0)} done`,
            run: () => { state.selectedEpicId = e.id; state.selectedSpecKey = "master"; setTab("epics"); },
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
        listEl.innerHTML = '<div class="empty-state">No matching commands, epics, cards, or decisions.</div>';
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
    initTheme();
    initDialogFallback();
    initCommandPalette();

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
    globalSearch.addEventListener("input", (e) => {
      state.globalQuery = e.target.value;
      syncSearchChrome();
      renderActiveTab();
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
    document.getElementById("quickAddBtn").addEventListener("click", () => openQuickAddModal());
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
    document.getElementById("chatToggleBtn").addEventListener("click", async () => {
      state.chatOpen = !state.chatOpen;
      renderChat();
      if (state.chatOpen) {
        if (!state.chatLoaded && RUNTIME.chat_state_api) {
          await loadChatState(null);
        }
        document.getElementById("chatInput").focus();
      }
    });
    document.getElementById("chatCloseBtn").addEventListener("click", () => {
      state.chatOpen = false;
      renderChat();
    });
    document.getElementById("chatForm").addEventListener("submit", (ev) => {
      ev.preventDefault();
      const input = document.getElementById("chatInput");
      const val = input.value;
      input.value = "";
      sendChatMessage(val);
    });

    syncQueueRevsFromSnapshot(SNAP);
    updateHeader();
    const hashTab = (window.location.hash || "").replace(/^#/, "");
    setTab(hashTab || "overview", false);
    window.addEventListener("hashchange", () => {
      const h = (window.location.hash || "").replace(/^#/, "");
      if (h && h !== state.tab) setTab(h, false);
    });

    if (LIVE_API) {
      setInterval(() => refreshSnapshot(false), 5000);
      if (RUNTIME.board_api) {
        setInterval(() => {
          if (state.tab === "board" || state.tab === "overview") refreshBoardLive();
        }, 3000);
      }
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
      findPriorityTies,
    };
  }

  if (_HAS_DOCUMENT) {
    init();
  }
})();
