(function () {
  "use strict";

  let SNAP = window.__EOS_SNAPSHOT__ || {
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
  const LIVE_API = window.__EOS_LIVE_API__ || null;
  const RUNTIME = window.__EOS_RUNTIME__ || {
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
    kanbanHideDone: false,
    selectedEpicId: null,
    selectedSpecKey: "master",
    epicSort: "newest", // "newest" | "oldest" | "num_desc" | "num_asc" | "active"
    dagEpic: null,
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
    kgSelectedNodeId: null,
    auditQuery: "",
    auditSort: "newest", // "newest" | "oldest" | "epic" | "standing"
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
  };

  // --- Utilities ---
  function esc(str) {
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function safeUrl(url) {
    const trimmed = String(url || "").trim();
    if (/^(https?:|mailto:|file:|#)/i.test(trimmed)) return trimmed;
    return "";
  }

  function inlineMd(raw) {
    let s = esc(raw);
    s = s.replace(/`([^`]+)`/g, "<code>$1</code>");
    s = s.replace(/\[([^\]]+)\]\(([^)]+)\)/g, (_, label, href) => {
      const clean = safeUrl(href.replace(/&amp;/g, "&"));
      if (!clean) return label;
      const target = /^https?:/i.test(clean) ? ' target="_blank" rel="noopener noreferrer"' : "";
      return `<a href="${esc(clean)}"${target}>${label}</a>`;
    });
    s = s.replace(/(^|[\s(])(https?:\/\/[^\s<)]+)/g, (_, pre, href) => {
      const clean = safeUrl(href.replace(/&amp;/g, "&"));
      return `${pre}<a href="${esc(clean)}" target="_blank" rel="noopener noreferrer">${href}</a>`;
    });
    s = s.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    s = s.replace(/(^|[^*])\*([^*]+)\*/g, "$1<em>$2</em>");
    return s;
  }

  function renderMarkdown(md) {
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
        out.push(`<h${lvl}>${inlineMd(hm[2])}</h${lvl}>`);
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
        out.push(`<blockquote>${qLines.map(inlineMd).join("<br>")}</blockquote>`);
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
        out.push(
          "<table><thead><tr>" +
            headers.map((h) => `<th>${inlineMd(h)}</th>`).join("") +
            "</tr></thead><tbody>" +
            rows.map((r) => "<tr>" + headers.map((_, idx) => `<td>${inlineMd(r[idx] || "")}</td>`).join("") + "</tr>").join("") +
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
        out.push(`<li>${inlineMd(ulm[1])}</li>`);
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
        out.push(`<li>${inlineMd(ulm ? ulm[1] : olm[1])}</li>`);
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
      out.push(`<p>${inlineMd(pLines.join(" "))}</p>`);
    }
    closeList();
    return out.join("\n");
  }

  function showToast(message, kind) {
    const stack = document.getElementById("toastStack");
    if (!stack) return;
    const node = document.createElement("div");
    node.className = `toast toast-${kind || "ok"}`;
    node.innerHTML = `<span>${esc(message)}</span><button type="button" class="btn btn-sm" aria-label="Dismiss">×</button>`;
    node.querySelector("button").addEventListener("click", () => node.remove());
    stack.appendChild(node);
    setTimeout(() => {
      if (node.parentNode) node.remove();
    }, 5500);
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

  // --- API Helpers ---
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
        if (res.status === 409 && data.error === "card_claimed_by_agent") {
          showToast(data.message || "Card is claimed by an active agent and cannot be modified mid-flight.", "warn");
        } else {
          showToast(data.message || data.error || "Action failed.", "error");
        }
        return null;
      }
      if (data.snapshot) {
        SNAP = data.snapshot;
        updateHeader();
        renderActiveTab();
      }
      showToast((data.result && data.result.message) || "Updated EOS state.", "ok");
      return data.result || { ok: true };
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
  const inspectorDialog = document.getElementById("inspectorDialog");
  const inspectorTitle = document.getElementById("inspectorTitle");
  const inspectorBadges = document.getElementById("inspectorBadges");
  const inspectorBody = document.getElementById("inspectorBody");

  function initDialogFallback() {
    if (!("closedBy" in HTMLDialogElement.prototype)) {
      const outside = (e, dlg) => {
        const r = dlg.getBoundingClientRect();
        return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
      };
      let pressedOutside = false;
      inspectorDialog.addEventListener("pointerdown", (e) => {
        pressedOutside = outside(e, inspectorDialog);
      });
      inspectorDialog.addEventListener("pointerup", (e) => {
        if (pressedOutside && outside(e, inspectorDialog)) inspectorDialog.close();
      });
    }
    inspectorDialog.addEventListener("close", () => {
      inspectorDialog.returnValue = "";
      state.activeInspectorUid = null;
      state.activeInspectorForm = null;
    });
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
            const safe = safeUrl(u);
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
      if (it.path) {
        const cursorUri = "cursor://file" + encodeURI(it.path.startsWith("/") ? it.path : "/" + it.path);
        sessionActions.push(`<a class="btn btn-sm" href="${esc(cursorUri)}">Open in Grok Build / Cursor</a>`);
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
      <button type="button" class="btn btn-sm" data-copy-path="${esc(it.path)}">Copy Path</button>
    </div>`;

    const formHtml = renderInspectorForm(it);
    const bodyHtml = `${claimedBannerHtml}${actionsHtml}${formHtml}${warningHtml}<div class="meta-grid">${metaCells.join("")}</div><div class="md-body">${renderMarkdown(it.markdown)}</div>`;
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

  function openQuickAddModal() {
    const epics = SNAP.epics || [];
    const wchStreams = (SNAP.streams || []).filter((s) => s.kind === "markdown_table");
    const ideasEpic = epics.find((e) => e.category === "ideas") || epics[0];
    const bodyHtml = `
      <form class="inline-form" id="quickAddForm">
        <label>
          <div class="meta-cell-label" style="margin-bottom:4px">Action Type</div>
          <select name="kind" id="qaKindSel">
            <option value="idea">New Deferred Idea Card</option>
            <option value="card">New Epic Work Card</option>
            <option value="inbox">Queue Owner Inbox Directive</option>
            ${wchStreams.length ? '<option value="watchlist">Add Watchlist Row</option>' : ""}
          </select>
        </label>
        <label id="qaEpicRow">
          <div class="meta-cell-label" style="margin-bottom:4px">Target Epic</div>
          <select name="epic_id">
            ${epics.map((e) => `<option value="${esc(e.id)}" ${ideasEpic && e.id === ideasEpic.id ? "selected" : ""}>${esc(e.id)} — ${esc(e.title.slice(0, 48))}</option>`).join("")}
          </select>
        </label>
        <label id="qaTitleRow">
          <div class="meta-cell-label" style="margin-bottom:4px">Title / Item Name</div>
          <input name="title" type="text" required placeholder="Concise title or tool name…">
        </label>
        <label id="qaUrlRow" hidden>
          <div class="meta-cell-label" style="margin-bottom:4px">URL / Repo (optional)</div>
          <input name="url" type="url" placeholder="https://…">
        </label>
        <label>
          <div class="meta-cell-label" style="margin-bottom:4px">Details / Directive / Notes</div>
          <textarea name="details" placeholder="Scope, trigger, or instruction for agents…"></textarea>
        </label>
        <label id="qaTagsRow">
          <div class="meta-cell-label" style="margin-bottom:4px">Tags (comma-separated, optional)</div>
          <input name="tags" type="text" placeholder="idea, ux, security">
        </label>
        <div style="display:flex;gap:8px">
          <button type="submit" class="btn btn-primary">Save to EOS</button>
        </div>
      </form>
    `;
    openInspector({
      title: "Quick Add to EOS",
      badgesHtml: '<span class="pill pill-writable">Atomic Write</span>',
      bodyHtml,
    });
    const kindSel = document.getElementById("qaKindSel");
    const syncFields = () => {
      const k = kindSel.value;
      document.getElementById("qaEpicRow").hidden = k === "watchlist";
      document.getElementById("qaUrlRow").hidden = k !== "watchlist";
      document.getElementById("qaTagsRow").hidden = k === "inbox" || k === "watchlist";
    };
    kindSel.addEventListener("change", syncFields);
    syncFields();

    document.getElementById("quickAddForm").addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const fd = new FormData(ev.target);
      const kind = fd.get("kind");
      let ok = null;
      if (kind === "idea") {
        ok = await executeControlAction("quick_capture_card", {
          epic_id: fd.get("epic_id"),
          title: fd.get("title"),
          stage: "IDE",
          status: "deferred",
          scope: fd.get("details") || fd.get("title"),
          tags: fd.get("tags") || "idea,deferred",
        });
      } else if (kind === "card") {
        ok = await executeControlAction("quick_capture_card", {
          epic_id: fd.get("epic_id"),
          title: fd.get("title"),
          status: "todo",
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
      bodyHtml: `<div class="meta-grid">${metaCells.join("")}</div><div class="md-body">${renderMarkdown(d.markdown)}</div>`,
    });
  }

  // --- Header & Tab Switching ---
  function updateHeader() {
    const m = SNAP.meta || {};
    const c = m.counts || {};
    document.getElementById("repoTitle").textContent = m.repo_name || m.repo_id || "EOS Dashboard";
    const metaBits = [
      `<span>Repo: <code>${esc(m.repo_id || "")}</code></span>`,
      `<span>Generated: ${esc(m.generated_at || "")}</span>`,
      `<span class="pill pill-mono">#${esc(m.snapshot_hash || "")}</span>`,
    ];
    if (LIVE_API) {
      metaBits.push(
        RUNTIME.writable
          ? `<span class="pill pill-writable">Control Plane Active (Claimed Cards Locked)</span>`
          : `<span class="pill pill-live">Live Read-Only Server</span>`
      );
      document.getElementById("refreshBtn").hidden = false;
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
    document.getElementById("count-audit").textContent = String(
      (c.decisions || 0) + (c.stale_evidence || 0) + (c.awaiting_owner || 0) + (c.owner_inbox_pending || 0)
    );
  }

  function setTab(tabName, updateHash) {
    const valid = ["overview", "kanban", "epics", "dag", "knowledge", "audit"];
    if (!valid.includes(tabName)) tabName = "overview";
    state.tab = tabName;
    document.querySelectorAll(".tab-btn").forEach((btn) => {
      btn.setAttribute("aria-selected", String(btn.dataset.tab === tabName));
    });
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
  }

  // --- Tab 1: Overview ---
  function renderOverview() {
    const el = document.getElementById("panel-overview");
    const c = (SNAP.meta && SNAP.meta.counts) || {};
    const streams = SNAP.streams || [];
    const items = SNAP.items || [];
    const claimedItems = items.filter((i) => i.item_kind === "card" && i.claimed);
    const readyItems = items.filter((i) => i.item_kind === "card" && i.effective_status === "ready");
    const awaiting = (SNAP.audit && SNAP.audit.awaiting_owner) || [];
    const overdue = (SNAP.audit && SNAP.audit.overdue_ledger) || [];
    const pendingInbox = (SNAP.owner_inbox || []).filter((e) => e.status === "pending");
    const recentDecisions = (SNAP.decisions || []).slice(0, 8);

    const kpis = [
      { label: "Streams", val: c.streams || 0, sub: `${c.epics || 0} epics · ${c.specs || 0} specs` },
      { label: "Claimed (Locked)", val: c.claimed || 0, sub: `Active agent work · ${c.held || 0} held`, color: c.claimed ? "var(--claimed)" : "" },
      { label: "Ready Now", val: c.ready_now || 0, sub: `${c.blocked || 0} blocked · priority-ordered`, color: "var(--ok)" },
      { label: "Completed", val: c.done || 0, sub: `of ${c.cards || 0} total EOS cards` },
      { label: "Awaiting & Inbox", val: (c.awaiting_owner || 0) + (c.owner_inbox_pending || 0), sub: `${c.owner_inbox_pending || 0} pending inbox · ${c.overdue_ledger || 0} due ≤7d`, color: (c.awaiting_owner || c.owner_inbox_pending) ? "var(--warn)" : "" },
      { label: "Knowledge Graph", val: c.knowledge_nodes || 0, sub: `${c.knowledge_edges || 0} edges · ${c.stale_evidence || 0} stale`, color: c.stale_evidence ? "var(--danger)" : "" },
    ];

    el.innerHTML = `
      <div class="kpi-grid">
        ${kpis
          .map(
            (k) => `<div class="kpi-card">
          <div class="kpi-label">${esc(k.label)}</div>
          <div class="kpi-value" style="${k.color ? "color:" + k.color : ""}">${esc(k.val)}</div>
          <div class="kpi-sub">${esc(k.sub)}</div>
        </div>`
          )
          .join("")}
      </div>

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
                        <div class="list-row-title"><span class="pill pill-mono">${esc(it.id)}</span> ${esc(it.title)}</div>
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
  function renderKanbanCard(it) {
    const tags = (it.tags || []).slice(0, 3);
    const crmMeta = [it.org, it.contact, it.pipeline_stage, it.next_due ? `Due ${it.next_due}` : ""].filter(Boolean);
    const cardClasses = ["k-card"];
    if (it.claimed) cardClasses.push("is-claimed");
    else if (it.hold) cardClasses.push("is-held");
    const canDrag = RUNTIME.writable && it.item_kind === "card" && (it.claimed || ["todo", "deferred", "blocked"].includes(it.status));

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
          ${it.priority != null ? `<span class="pill pill-prio">P${esc(it.priority)}</span>` : ""}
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
    return list.slice().sort((a, b) => {
      if (Boolean(a.claimed) !== Boolean(b.claimed)) return a.claimed ? -1 : 1;
      const ap = a.priority != null ? a.priority : 999999;
      const bp = b.priority != null ? b.priority : 999999;
      if (ap !== bp) return ap - bp;
      return 0;
    });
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
        await executeControlAction("reorder_cards", {
          epic_id: draggedEpic,
          dragged_card_id: fromId,
          ordered_card_ids: ids,
        });
      });
    });
  }

  function renderKanban() {
    const el = document.getElementById("panel-kanban");
    const streams = SNAP.streams || [];
    const epics = SNAP.epics || [];
    const allItems = SNAP.items || [];
    const allTags = Array.from(new Set(allItems.flatMap((i) => i.tags || []))).sort();

    const filtered = allItems.filter((it) => {
      if (state.kanbanStream !== "all" && it.stream_id !== state.kanbanStream) return false;
      if (state.kanbanEpic !== "all" && it.epic_id !== state.kanbanEpic) return false;
      if (state.kanbanTag !== "all" && !(it.tags || []).includes(state.kanbanTag)) return false;
      if (state.kanbanHideDone && ["done", "moved", "dropped"].includes(it.status)) return false;
      if (state.globalQuery) {
        const blob = `${it.id} ${it.title} ${it.epic_id} ${it.stream_title} ${it.excerpt} ${(it.tags || []).join(" ")} ${it.org} ${it.contact} ${it.claimed_by || ""}`;
        if (!matchesQuery(blob, state.globalQuery)) return false;
      }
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
          <span class="pill">${filtered.length} shown</span>
        </div>
      </div>
      <div class="kanban-board">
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
              ${col.items.length ? col.items.map(renderKanbanCard).join("") : '<div class="empty-state">No matching items.</div>'}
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
    bindKanbanDrag(el);
  }

  // --- Tab 3: Epics & Specs ---
  function epicNumOf(e) {
    if (typeof e.epic_num === "number") return e.epic_num;
    const m = String(e.id || "").match(/EPIC_(\d+)/i);
    return m ? parseInt(m[1], 10) : 0;
  }

  function renderEpics() {
    const el = document.getElementById("panel-epics");
    const epics = (SNAP.epics || [])
      .filter((e) => matchesQuery(`${e.id} ${e.title} ${e.scope} ${e.stream_title}`, state.globalQuery))
      .slice();

    const healthRank = { attention: 0, active: 1, todo: 2, deferred: 3, complete: 4 };
    epics.sort((a, b) => {
      const da = String(a.updated_at || a.last_checkpoint || "");
      const db = String(b.updated_at || b.last_checkpoint || "");
      const na = epicNumOf(a);
      const nb = epicNumOf(b);
      if (state.epicSort === "oldest") {
        return da.localeCompare(db) || (na - nb) || String(a.id).localeCompare(String(b.id));
      }
      if (state.epicSort === "num_desc") {
        return (nb - na) || db.localeCompare(da) || String(b.id).localeCompare(String(a.id));
      }
      if (state.epicSort === "num_asc") {
        return (na - nb) || da.localeCompare(db) || String(a.id).localeCompare(String(b.id));
      }
      if (state.epicSort === "active") {
        const ha = healthRank[a.health] != null ? healthRank[a.health] : 9;
        const hb = healthRank[b.health] != null ? healthRank[b.health] : 9;
        return (ha - hb) || db.localeCompare(da) || (nb - na);
      }
      // Default: "newest" (most recent first, tie-break by highest epic number)
      return db.localeCompare(da) || (nb - na) || String(b.id).localeCompare(String(a.id));
    });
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
        <div class="md-body">${renderMarkdown(doc.markdown)}</div>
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
              <option value="newest" ${state.epicSort === "newest" ? "selected" : ""}>Newest first</option>
              <option value="oldest" ${state.epicSort === "oldest" ? "selected" : ""}>Oldest first</option>
              <option value="num_desc" ${state.epicSort === "num_desc" ? "selected" : ""}>Epic # (High → Low)</option>
              <option value="num_asc" ${state.epicSort === "num_asc" ? "selected" : ""}>Epic # (Low → High)</option>
              <option value="active" ${state.epicSort === "active" ? "selected" : ""}>Active / Attention first</option>
            </select>
          </div>
          ${epics
            .map((e) => {
              const tot = e.status_summary.total || 0;
              const done = (e.status_summary.done || 0) + (e.status_summary.moved || 0);
              const pct = tot ? Math.round((done / tot) * 100) : 0;
              const shortDate = String(e.updated_at || e.last_checkpoint || "").slice(0, 10);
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
    const el = document.getElementById("panel-dag");
    const epics = SNAP.epics || [];
    const allNodes = (SNAP.dag && SNAP.dag.nodes) || [];
    const allEdges = (SNAP.dag && SNAP.dag.edges) || [];

    if (state.dagEpic === null) {
      if (allNodes.length <= 24) {
        state.dagEpic = "all";
      } else {
        const edgeEpics = new Set(allEdges.filter((e) => e.rel === "depends_on").map((e) => e.from.split("/")[0]));
        const preferred =
          epics.find((e) => edgeEpics.has(e.id) && e.health === "active") ||
          epics.find((e) => edgeEpics.has(e.id)) ||
          epics[0];
        state.dagEpic = preferred ? preferred.id : "all";
      }
    }

    const nodes = allNodes.filter((n) => {
      if (state.dagEpic !== "all" && n.epic_id !== state.dagEpic) return false;
      if (state.globalQuery && !matchesQuery(`${n.id} ${n.title} ${n.epic_id}`, state.globalQuery)) return false;
      return true;
    });
    const nodeSet = new Set(nodes.map((n) => n.uid));
    const edges = allEdges.filter((e) => {
      if (!nodeSet.has(e.from) || !nodeSet.has(e.to)) return false;
      if (!state.dagShowRelated && e.rel === "related") return false;
      return true;
    });

    const NODE_W = 224;
    const NODE_H = 68;
    const COL_GAP = 72;
    const ROW_GAP = 24;
    const byCol = new Map();
    nodes.forEach((n) => {
      const col = n.depth || 0;
      if (!byCol.has(col)) byCol.set(col, []);
      byCol.get(col).push(n);
    });
    const sortedCols = Array.from(byCol.keys()).sort((a, b) => a - b);
    const pos = new Map();
    let maxW = 900;
    let maxH = 480;
    sortedCols.forEach((colIdx, ci) => {
      const colNodes = byCol.get(colIdx);
      colNodes.sort((a, b) => (a.epic_id + a.id).localeCompare(b.epic_id + b.id));
      colNodes.forEach((n, ri) => {
        const x = 32 + ci * (NODE_W + COL_GAP);
        const y = 32 + ri * (NODE_H + ROW_GAP);
        pos.set(n.uid, { x, y });
        maxW = Math.max(maxW, x + NODE_W + 60);
        maxH = Math.max(maxH, y + NODE_H + 60);
      });
    });

    const vbW = Math.min(maxW, 1380);
    const vbH = Math.min(maxH, 620);
    const fitZoom = Math.min(1, Math.max(0.45, +((vbW - 36) / Math.max(vbW, maxW)).toFixed(2)));
    if (state.dagZoom == null) {
      state.dagZoom = fitZoom;
      state.dagPanX = 16;
      state.dagPanY = 16;
    }

    const edgesSvg = edges
      .map((e) => {
        const src = pos.get(e.to);
        const dst = pos.get(e.from);
        if (!src || !dst) return "";
        const x1 = src.x + NODE_W;
        const y1 = src.y + NODE_H / 2;
        const x2 = dst.x;
        const y2 = dst.y + NODE_H / 2;
        const dx = Math.max(40, Math.abs(x2 - x1) * 0.45);
        const dPath = `M ${x1} ${y1} C ${x1 + dx} ${y1}, ${x2 - dx} ${y2}, ${x2} ${y2}`;
        const nFrom = nodes.find((n) => n.uid === e.from);
        const nTo = nodes.find((n) => n.uid === e.to);
        const isCrit = state.dagHighlightCritical && nFrom && nTo && nFrom.critical_path && nTo.critical_path && e.rel === "depends_on";
        const stroke = isCrit ? "#f59e0b" : e.rel === "moved_to" ? "#9333ea" : e.rel === "related" ? "#94a3b8" : "#64748b";
        const dash = e.rel === "related" ? ' stroke-dasharray="5 4"' : e.rel === "moved_to" ? ' stroke-dasharray="7 3"' : "";
        return `<path d="${dPath}" fill="none" stroke="${stroke}" stroke-width="${isCrit ? 2.8 : 1.6}"${dash} marker-end="url(#dagArrow${isCrit ? "Crit" : ""})" opacity="${isCrit ? 0.95 : 0.72}" />`;
      })
      .join("");

    const nodesSvg = nodes
      .map((n) => {
        const p = pos.get(n.uid);
        if (!p) return "";
        const col = statusColor(n.effective_status);
        const ring = n.claimed
          ? ' stroke="#06b6d4" stroke-width="2.6"'
          : state.dagHighlightCritical && n.critical_path
          ? ' stroke="#f59e0b" stroke-width="2.4"'
          : ' stroke="var(--border-strong)" stroke-width="1.2"';
        const shortTitle = n.title.length > 28 ? n.title.slice(0, 27) + "…" : n.title;
        const subText = n.claimed
          ? `Claimed · ${n.claimed_by || "agent"}`
          : `${statusLabel(n.effective_status)}${n.critical_path ? " · Critical Path" : ""}`;
        return `<g class="dag-node" data-open-item="${esc(n.uid)}" transform="translate(${p.x},${p.y})" style="cursor:pointer">
          <rect width="${NODE_W}" height="${NODE_H}" rx="8" fill="var(--bg-elevated)"${ring} />
          <rect width="6" height="${NODE_H}" rx="2" fill="${col}" />
          <text x="14" y="21" font-family="var(--font-mono)" font-size="11" font-weight="700" fill="${col}">${esc(n.id)}</text>
          <text x="${NODE_W - 10}" y="21" text-anchor="end" font-size="10" fill="var(--text-muted)">${esc(n.epic_id)}</text>
          <text x="14" y="40" font-size="12" font-weight="600" fill="var(--text-primary)">${esc(shortTitle)}</text>
          <text x="14" y="56" font-size="10.5" fill="${n.claimed ? "#06b6d4" : "var(--text-secondary)"}">${esc(subText)}</text>
        </g>`;
      })
      .join("");

    el.innerHTML = `
      <div class="toolbar">
        <div class="toolbar-group">
          <select id="dagEpicSel" aria-label="Select epic for DAG">
            <option value="all" ${state.dagEpic === "all" ? "selected" : ""}>All Epics (${allNodes.length} cards)</option>
            ${epics.map((e) => `<option value="${esc(e.id)}" ${state.dagEpic === e.id ? "selected" : ""}>${esc(e.id)} — ${esc(e.title.slice(0, 38))}</option>`).join("")}
          </select>
          <label class="checkbox-label">
            <input type="checkbox" id="dagCritChk" ${state.dagHighlightCritical ? "checked" : ""}> Highlight critical path
          </label>
          <label class="checkbox-label">
            <input type="checkbox" id="dagRelChk" ${state.dagShowRelated ? "checked" : ""}> Show cross-epic / related
          </label>
        </div>
        <div class="toolbar-group">
          <button type="button" class="btn btn-sm" id="dagZoomOut">−</button>
          <span class="pill pill-mono" id="dagZoomVal">${Math.round(state.dagZoom * 100)}%</span>
          <button type="button" class="btn btn-sm" id="dagZoomIn">+</button>
          <button type="button" class="btn btn-sm" id="dagReset">Reset View</button>
        </div>
      </div>

      <div class="dag-stage" id="dagStage">
        ${
          nodes.length
            ? `<svg id="dagSvg" viewBox="0 0 ${vbW} ${vbH}" preserveAspectRatio="xMinYMin meet">
                <defs>
                  <marker id="dagArrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                    <path d="M 0 1 L 10 5 L 0 9 z" fill="#64748b" />
                  </marker>
                  <marker id="dagArrowCrit" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                    <path d="M 0 1 L 10 5 L 0 9 z" fill="#f59e0b" />
                  </marker>
                </defs>
                <g id="dagViewport" transform="translate(${state.dagPanX},${state.dagPanY}) scale(${state.dagZoom})">
                  ${edgesSvg}
                  ${nodesSvg}
                </g>
              </svg>`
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
        <span style="margin-left:auto">Drag canvas to pan · Click any node to inspect</span>
      </div>
    `;

    document.getElementById("dagEpicSel").addEventListener("change", (e) => {
      state.dagEpic = e.target.value;
      state.dagPanX = 16;
      state.dagPanY = 16;
      state.dagZoom = null;
      renderDag();
    });
    document.getElementById("dagCritChk").addEventListener("change", (e) => {
      state.dagHighlightCritical = e.target.checked;
      renderDag();
    });
    document.getElementById("dagRelChk").addEventListener("change", (e) => {
      state.dagShowRelated = e.target.checked;
      renderDag();
    });

    const applyTransform = () => {
      const vp = document.getElementById("dagViewport");
      if (vp) vp.setAttribute("transform", `translate(${state.dagPanX},${state.dagPanY}) scale(${state.dagZoom})`);
      const zv = document.getElementById("dagZoomVal");
      if (zv) zv.textContent = `${Math.round(state.dagZoom * 100)}%`;
    };
    document.getElementById("dagZoomIn").addEventListener("click", () => {
      state.dagZoom = Math.min(2.2, +(state.dagZoom + 0.15).toFixed(2));
      applyTransform();
    });
    document.getElementById("dagZoomOut").addEventListener("click", () => {
      state.dagZoom = Math.max(0.35, +(state.dagZoom - 0.15).toFixed(2));
      applyTransform();
    });
    document.getElementById("dagReset").addEventListener("click", () => {
      state.dagZoom = fitZoom;
      state.dagPanX = 16;
      state.dagPanY = 16;
      applyTransform();
    });

    const stage = document.getElementById("dagStage");
    let dragging = false;
    let startX = 0;
    let startY = 0;
    stage.addEventListener("pointerdown", (e) => {
      if (e.target.closest(".dag-node")) return;
      dragging = true;
      stage.classList.add("dragging");
      startX = e.clientX - state.dagPanX;
      startY = e.clientY - state.dagPanY;
    });
    window.addEventListener("pointermove", (e) => {
      if (!dragging) return;
      state.dagPanX = e.clientX - startX;
      state.dagPanY = e.clientY - startY;
      applyTransform();
    });
    window.addEventListener("pointerup", () => {
      if (dragging) {
        dragging = false;
        stage.classList.remove("dragging");
      }
    });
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
      const da = String(a.updated_at || "");
      const db = String(b.updated_at || "");
      if (state.kgSort === "oldest") {
        return da.localeCompare(db) || String(a.label || "").localeCompare(String(b.label || ""));
      }
      if (state.kgSort === "alpha") {
        return String(a.label || "").localeCompare(String(b.label || ""));
      }
      // Default: "newest"
      return db.localeCompare(da) || String(a.label || "").localeCompare(String(b.label || ""));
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
        svgParts.push(`<line x1="${6 + boxW}" y1="${y}" x2="${cx - centerW / 2}" y2="${cy}" stroke="#64748b" stroke-width="1.4" />`);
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
        svgParts.push(`<line x1="${cx + centerW / 2}" y1="${cy}" x2="${W - 6 - boxW}" y2="${y}" stroke="var(--accent)" stroke-width="1.4" />`);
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

    el.innerHTML = `
      <div class="toolbar">
        <div class="toolbar-group">
          <input type="search" id="kgSearchInput" value="${esc(state.kgQuery)}" placeholder="Search knowledge graph (nodes, tags, paths, claims…)" style="min-width:260px">
          <select id="kgKindSel" aria-label="Filter by node kind">
            <option value="all">All Kinds (${nodes.length})</option>
            ${kinds.map((k) => `<option value="${esc(k)}" ${state.kgKind === k ? "selected" : ""}>${esc(k)}</option>`).join("")}
          </select>
          <select id="kgStreamSel" aria-label="Filter by stream">
            <option value="all">All Streams</option>
            ${streams.map((s) => `<option value="${esc(s.id)}" ${state.kgStream === s.id ? "selected" : ""}>${esc(s.title)}</option>`).join("")}
          </select>
          <select id="kgSortSel" aria-label="Sort knowledge graph nodes">
            <option value="newest" ${state.kgSort === "newest" ? "selected" : ""}>Newest first</option>
            <option value="oldest" ${state.kgSort === "oldest" ? "selected" : ""}>Oldest first</option>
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
          <div class="kg-results">
            ${
              matched.length
                ? matched
                    .slice(0, 120)
                    .map(
                      (n) => `<button type="button" class="list-row" style="${selected && selected.id === n.id ? "border-color:var(--accent);background:var(--accent-soft)" : ""}" data-kg-select="${esc(n.id)}">
                <div>
                  <div class="list-row-title"><span class="pill pill-mono">${esc(n.kind)}</span> ${esc(n.label)}</div>
                  <div class="list-row-meta">${n.updated_at ? esc(String(n.updated_at).slice(0, 10)) + " · " : ""}${esc(n.rel_path || n.id)}${n.summary ? " — " + esc(n.summary.slice(0, 100)) : ""}</div>
                </div>
                ${n.stale ? '<span class="pill pill-danger">Stale</span>' : `<span class="pill">${esc(n.status)}</span>`}
              </button>`
                    )
                    .join("")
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
      renderKnowledge();
      const refreshed = document.getElementById("kgSearchInput");
      if (refreshed) {
        refreshed.focus();
        refreshed.setSelectionRange(refreshed.value.length, refreshed.value.length);
      }
    });
    document.getElementById("kgKindSel").addEventListener("change", (e) => {
      state.kgKind = e.target.value;
      renderKnowledge();
    });
    document.getElementById("kgStreamSel").addEventListener("change", (e) => {
      state.kgStream = e.target.value;
      renderKnowledge();
    });
    document.getElementById("kgSortSel").addEventListener("change", (e) => {
      state.kgSort = e.target.value;
      renderKnowledge();
    });
    document.getElementById("kgStaleChk").addEventListener("change", (e) => {
      state.kgStaleOnly = e.target.checked;
      renderKnowledge();
    });
  }

  // --- Tab 6: Decisions & Evidence Audit ---
  function renderAudit() {
    const el = document.getElementById("panel-audit");
    const q = (state.auditQuery || state.globalQuery || "").trim();
    const decisions = (SNAP.decisions || [])
      .filter((d) => matchesQuery(`${d.id} ${d.title} ${d.epic_id} ${d.summary}`, q))
      .slice();

    decisions.sort((a, b) => {
      const da = String(a.sort_date || a.date || a.id || "");
      const db = String(b.sort_date || b.date || b.id || "");
      if (state.auditSort === "oldest") {
        return da.localeCompare(db) || String(a.id || "").localeCompare(String(b.id || ""));
      }
      if (state.auditSort === "epic") {
        return String(b.epic_id || "").localeCompare(String(a.epic_id || "")) || db.localeCompare(da) || String(b.id || "").localeCompare(String(a.id || ""));
      }
      if (state.auditSort === "standing") {
        return (Number(Boolean(b.standing)) - Number(Boolean(a.standing))) || db.localeCompare(da) || String(b.id || "").localeCompare(String(a.id || ""));
      }
      // Default: "newest"
      return db.localeCompare(da) || String(b.id || "").localeCompare(String(a.id || ""));
    });
    const stale = (SNAP.audit && SNAP.audit.stale_evidence) || [];
    const awaiting = (SNAP.audit && SNAP.audit.awaiting_owner) || [];
    const overdue = (SNAP.audit && SNAP.audit.overdue_ledger) || [];
    const inbox = SNAP.owner_inbox || [];
    const errors = (SNAP.audit && SNAP.audit.parse_errors) || [];

    el.innerHTML = `
      <div class="toolbar">
        <div class="toolbar-group">
          <input type="search" id="auditSearch" value="${esc(state.auditQuery)}" placeholder="Filter decisions by ID, epic, or text…" style="min-width:260px">
          <select id="auditSortSel" aria-label="Sort decisions">
            <option value="newest" ${state.auditSort === "newest" ? "selected" : ""}>Newest first</option>
            <option value="oldest" ${state.auditSort === "oldest" ? "selected" : ""}>Oldest first</option>
            <option value="epic" ${state.auditSort === "epic" ? "selected" : ""}>By Epic (newest)</option>
            <option value="standing" ${state.auditSort === "standing" ? "selected" : ""}>Standing first</option>
          </select>
        </div>
        <div class="toolbar-group">
          <span class="pill">${decisions.length} decisions</span>
          <span class="pill ${stale.length ? "pill-danger" : "pill-ready"}">${stale.length} stale evidence</span>
          <span class="pill">${awaiting.length} awaiting owner</span>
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

      <div class="overview-columns" style="margin-bottom:16px">
        <div class="panel">
          <h2 class="section-heading">Stale Evidence &amp; Claims <span class="pill ${stale.length ? "pill-danger" : "pill-ready"}">${stale.length}</span></h2>
          <div class="list-stack">
            ${
              stale.length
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
                : '<div class="empty-state">All indexed evidence references and claim bindings are current.</div>'
            }
          </div>
        </div>

        <div class="panel">
          <h2 class="section-heading">Upcoming &amp; Overdue Follow-Ups (CRM / Ledger) <span class="pill">${overdue.length}</span></h2>
          <div class="list-stack">
            ${
              overdue.length
                ? overdue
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
                : '<div class="empty-state">No ledger follow-ups due within 7 days.</div>'
            }
          </div>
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

    openDialogSafe();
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

  // --- Live Server Refresh ---
  async function refreshSnapshot(force) {
    if (!LIVE_API) return;
    try {
      const url = force ? `${LIVE_API}?refresh=1` : LIVE_API;
      const res = await fetch(url, { cache: "no-store" });
      if (!res.ok) return;
      const next = await res.json();
      const prevHash = SNAP.meta && SNAP.meta.snapshot_hash;
      const nextHash = next.meta && next.meta.snapshot_hash;
      if (force || prevHash !== nextHash) {
        SNAP = next;
        updateHeader();
        renderActiveTab();
      }
    } catch (e) {}
  }

  // --- Bootstrap ---
  function init() {
    initTheme();
    initDialogFallback();

    document.querySelectorAll(".tab-btn").forEach((btn) => {
      btn.addEventListener("click", () => setTab(btn.dataset.tab));
    });

    const globalSearch = document.getElementById("globalSearch");
    globalSearch.addEventListener("input", (e) => {
      state.globalQuery = e.target.value;
      renderActiveTab();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "/" && document.activeElement !== globalSearch && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)) {
        e.preventDefault();
        globalSearch.focus();
      }
    });

    document.getElementById("refreshBtn").addEventListener("click", () => refreshSnapshot(true));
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

    updateHeader();
    const hashTab = (window.location.hash || "").replace(/^#/, "");
    setTab(hashTab || "overview", false);
    window.addEventListener("hashchange", () => {
      const h = (window.location.hash || "").replace(/^#/, "");
      if (h && h !== state.tab) setTab(h, false);
    });

    if (LIVE_API) {
      setInterval(() => refreshSnapshot(false), 5000);
    }
  }

  init();
})();
