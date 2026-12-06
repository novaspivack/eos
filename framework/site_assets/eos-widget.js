/* EOS Public Progress Map Web Component (<eos-progress-map>)
 * Zero-CDN, Shadow-DOM, safe DOM/SVG construction (no HTML string injection).
 */
(function (rootScope) {
  "use strict";

  var SVG_NS = "http://www.w3.org/2000/svg";
  var VALID_MODES = ["subway", "grid", "gantt"];
  var VALID_COLORS = ["status", "actor"];
  var VALID_THEMES = ["auto", "light", "dark"];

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
    var lower = raw.toLowerCase();
    if (
      lower.indexOf("javascript:") === 0 ||
      lower.indexOf("data:") === 0 ||
      lower.indexOf("vbscript:") === 0 ||
      lower.indexOf("file:") === 0 ||
      lower.indexOf("http:") === 0
    ) {
      return null;
    }
    if (raw.indexOf("://") !== -1 || raw.indexOf("//") === 0) {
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
    validateApplyUrl: validateApplyUrl,
    validateStatusUrl: validateStatusUrl,
    normalizeMode: normalizeMode,
    normalizeColor: normalizeColor,
    normalizeTheme: normalizeTheme,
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
      return ["src", "mode", "color", "theme", "apply-url"];
    }

    constructor() {
      super();
      this._shadow = this.attachShadow({ mode: "open" });
      this._data = null;
      this._error = "";
      this._selectedNode = null;
      this._mode = "subway";
      this._color = "status";
      this._loadedSrc = "";
    }

    connectedCallback() {
      this._mode = normalizeMode(this.getAttribute("mode"));
      this._color = normalizeColor(this.getAttribute("color"));
      this.render();
      this._loadIfNeeded();
    }

    attributeChangedCallback(name, _oldVal, newVal) {
      if (name === "mode") {
        this._mode = normalizeMode(newVal);
      } else if (name === "color") {
        this._color = normalizeColor(newVal);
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
        this._error = "Invalid status source URL (only relative paths or https:// URLs are allowed).";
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
          self.render();
        })
        .catch(function (err) {
          self._error = "Unable to load public status: " + (err && err.message ? err.message : String(err));
          self.render();
        });
    }

    _renderSubway(container, data) {
      var layout = computeSubwayLayout(data.progress_map || { nodes: [], edges: [] });
      var svg = svgEl("svg", {
        viewBox: "0 0 " + layout.width + " " + layout.height,
        class: "eos-svg",
        role: "img",
        "aria-label": "EOS Subway Progress Map"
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
          "stroke-width": ed.cross_epic ? 2 : 1.75,
          "stroke-dasharray": ed.cross_epic ? "5 3" : "none",
          "stroke-opacity": 0.75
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

      var shell = el("section", "eos-shell");
      var header = el("div", "eos-header");
      var titleWrap = el("div", "eos-title-wrap");
      var proj = (this._data && this._data.project) || {};
      var vel = (this._data && this._data.velocity) || {};
      titleWrap.appendChild(el("h2", "eos-title", proj.title || "EOS Community Swarm Progress"));
      var subText = this._data
        ? (vel.done || 0) + "/" + (vel.total_cards || 0) + " cards done (" + Number(vel.completion_pct || 0).toFixed(1) + "%)"
        : "Loading public progress...";
      titleWrap.appendChild(el("div", "eos-subtitle", subText));
      header.appendChild(titleWrap);

      var controls = el("div", "eos-controls");
      var modeGroup = el("div", "eos-btn-group");
      var self = this;
      var modeLabels = { subway: "Subway Map", grid: "Completion Grid", gantt: "Gantt Timeline" };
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
      var colorLabels = { status: "Status", actor: "Actor" };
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
        var cta = el("a", "eos-apply-cta", "Apply to Join Swarm");
        cta.href = validApply;
        cta.target = "_blank";
        cta.rel = "noopener noreferrer";
        controls.appendChild(cta);
      }

      header.appendChild(controls);
      shell.appendChild(header);

      if (this._error) {
        shell.appendChild(el("div", "eos-error", this._error));
        shadow.appendChild(shell);
        return;
      }

      if (!this._data) {
        shell.appendChild(el("div", "eos-canvas-wrap", "Waiting for public-status.json..."));
        shadow.appendChild(shell);
        return;
      }

      var badges = el("div", "eos-badges");
      badges.appendChild(el("span", "eos-badge", "Epics: " + (vel.epics_done || 0) + "/" + (vel.epics_total || 0)));
      badges.appendChild(el("span", "eos-badge", "In Progress: " + (vel.in_progress || 0)));
      badges.appendChild(el("span", "eos-badge", "Ready: " + (vel.ready || 0)));
      badges.appendChild(el("span", "eos-badge", "Blocked: " + (vel.blocked || 0)));
      if (this._data.lean_sorry_burndown && this._data.lean_sorry_burndown.available) {
        badges.appendChild(el("span", "eos-badge", "Lean sorrys: " + (this._data.lean_sorry_burndown.total_sorrys || 0)));
      }
      if (this._data.experiment_leaderboard && this._data.experiment_leaderboard.available) {
        var entries = this._data.experiment_leaderboard.entries || [];
        badges.appendChild(el("span", "eos-badge", "Experiments: " + entries.length));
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
          "status=" + (sn.effective_status || sn.status || ""),
          sn.stage ? "stage=" + sn.stage : "",
          sn.actor ? "actor=" + sn.actor : "unassigned"
        ].filter(Boolean).join(" | ");
        shell.appendChild(el("div", "eos-inspector", summary));
      }

      shadow.appendChild(shell);
    }
  }

  if (!customElements.get("eos-progress-map")) {
    customElements.define("eos-progress-map", EosProgressMapElement);
  }
})(typeof globalThis !== "undefined" ? globalThis : window);
