"""Automated tests for SwarmCNS v2.4.0 Dashboard UI capabilities:
1. Reclaim Snapshot Provenance & Keep/Discard Triage UI in Card Inspector.
2. Dashboard Settings — Preflight Coherence Gate Controls (GET/POST /api/settings).
3. Knowledge Graph Output Provenance Coverage Summary & Unlinked Tail.
4. Single-Banner Cap & Unified cns_jit_hints_v1 Dismissal Helper.
5. 14-locale parity & native translations for all new v2.4.0 UI i18n keys.
"""

from __future__ import annotations

import http.client
import io
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
ASSETS_DIR = FRAMEWORK / "site_assets"
I18N_DIR = ASSETS_DIR / "i18n"

if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_diff  # noqa: E402
import cns_site  # noqa: E402
import epic  # noqa: E402

EXPECTED_LOCALES = (
    "en",
    "es",
    "fr",
    "de",
    "pt",
    "ja",
    "zh",
    "zh-TW",
    "ar",
    "ko",
    "hi",
    "it",
    "nl",
    "he",
)

NEW_V240_I18N_KEYS = (
    "graphs.kg_coverage_all_linked",
    "graphs.kg_coverage_label",
    "graphs.kg_coverage_stale",
    "graphs.kg_coverage_summary",
    "graphs.kg_coverage_unlinked",
    "graphs.kg_unlinked_col_kind",
    "graphs.kg_unlinked_col_reason",
    "graphs.kg_unlinked_col_title",
    "graphs.kg_unlinked_col_uid",
    "graphs.kg_unlinked_tail_summary",
    "inspector.dirty_diff_discard_btn",
    "inspector.dirty_diff_head_sha",
    "inspector.dirty_diff_keep_btn",
    "inspector.dirty_diff_liveness",
    "inspector.dirty_diff_prev_owner",
    "inspector.dirty_diff_reclaimed_by",
    "inspector.dirty_diff_triage_discarded",
    "inspector.dirty_diff_triage_failed",
    "inspector.dirty_diff_triage_kept",
    "inspector.dirty_diff_triage_pending",
    "inspector.dirty_diff_triage_readonly",
    "inspector.dirty_diff_triage_saved_toast",
    "inspector.dirty_diff_triaged_meta",
    "inspector.dirty_diff_verify_fail",
    "inspector.dirty_diff_verify_pass",
    "inspector.dirty_diff_verify_unknown",
    "settings.preflight_block_hard_only",
    "settings.preflight_block_label",
    "settings.preflight_block_warn_only",
    "settings.preflight_mode_deep",
    "settings.preflight_mode_label",
    "settings.preflight_mode_light",
    "settings.preflight_mode_off",
    "settings.preflight_readonly_hint",
    "settings.preflight_save_btn",
    "settings.preflight_save_failed",
    "settings.preflight_saved_toast",
    "settings.preflight_subtitle",
    "settings.preflight_title",
)

PLACEHOLDER_RE = re.compile(r"\{[a-zA-Z0-9_]+\}")


@pytest.fixture(autouse=True)
def _isolated_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".cns"))
    monkeypatch.delenv("CNS_GLOBAL_SETTINGS_PATH", raising=False)
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_board.clear_caches()
    epic.clear_path_caches()
    yield


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def _init_test_repo(repo: Path, *, repo_id: str = "v240-ui-test") -> Path:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "tester@example.com")
    _git(repo, "config", "user.name", "Tester")
    cns_dir = repo / "cns"
    cns_dir.mkdir(exist_ok=True)
    (cns_dir / "cns_repo_config.yaml").write_text(
        f"repo_id: {repo_id}\n"
        "approval_authority: Owner\n"
        "worktree:\n  enabled: false\n"
        "validate:\n  worktree_check: false\n",
        encoding="utf-8",
    )
    (repo / "README.md").write_text(f"# {repo_id}\n", encoding="utf-8")
    ep_dir = repo / "specs" / "EPIC_001_TST"
    epic.init_epic(ep_dir, "EPIC_001_TST", "Test Epic", light=True)
    (ep_dir / "_cns" / "work" / "S1-01.md").write_text(
        "---\n"
        "id: S1-01\n"
        "title: Sample work card\n"
        "stage: S1\n"
        "status: todo\n"
        "created: '2026-12-16'\n"
        "---\n\n# S1-01\n\n## Scope\n\nSample work.\n",
        encoding="utf-8",
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "init v240 test repo")
    return repo


def _dispatch(
    server: Any,
    method: str,
    path: str,
    *,
    body: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    host: str | None = None,
) -> tuple[int, dict[str, Any]]:
    port = server.server_address[1]
    raw_bytes = b""
    req_hdrs = {"Host": host if host is not None else f"127.0.0.1:{port}"}
    if headers:
        req_hdrs.update(headers)
    if body is not None:
        raw_bytes = json.dumps(body).encode("utf-8")
        req_hdrs["Content-Type"] = "application/json"
        req_hdrs["Content-Length"] = str(len(raw_bytes))
    elif method == "POST":
        req_hdrs.setdefault("Content-Length", "0")

    class _FakeSocket:
        def __init__(self, req_data: bytes) -> None:
            self._in = io.BytesIO(req_data)
            self._out = io.BytesIO()

        def makefile(self, mode: str, *args: Any, **kwargs: Any):
            return self._in if "r" in mode else self._out

        def sendall(self, data: bytes) -> None:
            self._out.write(data)

        def close(self) -> None:
            return None

    req_lines = [f"{method} {path} HTTP/1.1"]
    for k, v in req_hdrs.items():
        req_lines.append(f"{k}: {v}")
    req_lines.append("")
    req_bytes = ("\r\n".join(req_lines) + "\r\n").encode("utf-8") + raw_bytes

    fake_sock = _FakeSocket(req_bytes)
    server.RequestHandlerClass(fake_sock, ("127.0.0.1", 55555), server)
    resp_raw = fake_sock._out.getvalue()

    class _FakeRespSock:
        def __init__(self, data: bytes) -> None:
            self._bio = io.BytesIO(data)

        def makefile(self, mode: str, *args: Any, **kwargs: Any):
            return self._bio

    resp = http.client.HTTPResponse(_FakeRespSock(resp_raw))  # type: ignore[arg-type]
    resp.begin()
    resp_body = resp.read()
    ctype = resp.getheader("Content-Type") or ""
    if "application/json" in ctype:
        return resp.status, json.loads(resp_body.decode("utf-8"))
    return resp.status, {"raw": resp_body.decode("utf-8", errors="replace")}


def _run_node(script: str) -> str:
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node binary not installed in test environment")
    proc = subprocess.run(
        [node_bin, "-"],
        input=script,
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, f"Node exited {proc.returncode}:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    return proc.stdout


def test_v240_static_assets_presence_and_js_syntax() -> None:
    html_text = (ASSETS_DIR / "index.html").read_text(encoding="utf-8")
    js_text = (ASSETS_DIR / "app.js").read_text(encoding="utf-8")
    css_text = (ASSETS_DIR / "styles.css").read_text(encoding="utf-8")

    # Preflight controls in index.html & app.js
    for tok in ("settingsPreflightMode", "settingsPreflightBlockOn", "settingsPreflightSaveBtn"):
        assert tok in html_text, f"{tok} missing from index.html"
        assert tok in js_text, f"{tok} missing from app.js"

    # Reclaim triage UI, Knowledge coverage UI, and Unified JIT hints in app.js
    for tok in (
        "dirtyDiffProvenanceStrip",
        "dirtyDiffTriageBadge",
        "dirtyDiffKeepBtn",
        "dirtyDiffDiscardBtn",
        "dirty_diff_triage_api",
        "kgProvenanceCoverageBar",
        "kgUnlinkedTailDetails",
        "cns_jit_hints_v1",
        "getActiveAdvisoryBanner",
    ):
        assert tok in js_text, f"{tok} missing from app.js"

    for css_tok in (
        ".dirty-diff-provenance-strip",
        ".dirty-diff-triage-bar",
        ".preflight-settings-card",
        ".kg-coverage-bar",
        ".kg-unlinked-table",
    ):
        assert css_tok in css_text, f"{css_tok} missing from styles.css"

    node_bin = shutil.which("node")
    if node_bin:
        chk = subprocess.run([node_bin, "--check", str(ASSETS_DIR / "app.js")], capture_output=True, text=True)
        assert chk.returncode == 0, chk.stderr


def test_v240_i18n_14_locales_parity_and_translations() -> None:
    en_cat = json.loads((I18N_DIR / "en.json").read_text(encoding="utf-8"))
    en_keys = list(en_cat.keys())
    assert en_keys == sorted(en_keys)

    for k in NEW_V240_I18N_KEYS:
        assert k in en_cat and en_cat[k].strip(), f"Missing en.json key {k}"

    for code in EXPECTED_LOCALES:
        cat = json.loads((I18N_DIR / f"{code}.json").read_text(encoding="utf-8"))
        assert list(cat.keys()) == en_keys, f"{code}.json key drift"
        for k in NEW_V240_I18N_KEYS:
            val = cat[k]
            assert isinstance(val, str) and val.strip(), f"Empty {code}:{k}"
            assert sorted(PLACEHOLDER_RE.findall(val)) == sorted(PLACEHOLDER_RE.findall(en_cat[k]))
            if code != "en" and k not in ("inspector.dirty_diff_head_sha", "graphs.kg_unlinked_col_uid"):
                assert val != en_cat[k], f"Untranslated {code}:{k}"

    zh_cat = json.loads((I18N_DIR / "zh.json").read_text(encoding="utf-8"))
    zhtw_cat = json.loads((I18N_DIR / "zh-TW.json").read_text(encoding="utf-8"))
    assert sum(1 for k in NEW_V240_I18N_KEYS if zh_cat[k] != zhtw_cat[k]) >= int(len(NEW_V240_I18N_KEYS) * 0.7)


def test_v240_node_ui_behaviors_reclaim_preflight_knowledge_and_banners() -> None:
    node_script = r"""
const fs = require("fs");
const vm = require("vm");
const assert = require("assert");

function makeElement(tagName) {
  const listeners = {};
  const attrs = {};
  const el = {
    tagName: String(tagName || "div").toUpperCase(),
    id: "",
    className: "",
    type: "",
    name: "",
    value: "",
    hidden: false,
    disabled: false,
    checked: false,
    open: false,
    title: "",
    dataset: {},
    style: {},
    children: [],
    _text: "",
    _innerHTML: "",
    classList: {
      toggle() {},
      add() {},
      remove() {},
      contains() { return false; },
    },
    setAttribute(k, v) {
      attrs[k] = String(v);
      if (k === "id") this.id = String(v);
    },
    getAttribute(k) { return Object.prototype.hasOwnProperty.call(attrs, k) ? attrs[k] : null; },
    appendChild(child) {
      if (child) this.children.push(child);
      return child;
    },
    removeChild(child) {
      this.children = this.children.filter((c) => c !== child);
      return child;
    },
    remove() {},
    addEventListener(ev, fn) {
      (listeners[ev] = listeners[ev] || []).push(fn);
    },
    dispatchEvent(ev) {
      const eventObj = Object.assign({ preventDefault() {}, target: el }, ev || {});
      for (const fn of (listeners[eventObj.type] || [])) fn(eventObj);
    },
    click() { this.dispatchEvent({ type: "click" }); },
    showModal() { this.open = true; },
    close() { this.open = false; },
    closest() { return null; },
    querySelector(sel) {
      if (typeof sel === "string" && sel.startsWith("#")) {
        const want = sel.slice(1);
        return findNode(el, (n) => n.id === want);
      }
      if (sel === ".toast-close-btn") return makeElement("button");
      return null;
    },
    querySelectorAll() { return []; },
    get firstChild() { return this.children[0] || null; },
    get textContent() {
      if (this.children.length) return this.children.map((c) => c.textContent || "").join("");
      return this._text;
    },
    set textContent(v) {
      this.children = [];
      this._text = String(v == null ? "" : v);
    },
    get innerHTML() { return this._innerHTML; },
    set innerHTML(v) { this._innerHTML = String(v == null ? "" : v); },
  };
  return el;
}

function findNode(root, pred) {
  if (!root) return null;
  if (pred(root)) return root;
  for (const ch of (root.children || [])) {
    const hit = findNode(ch, pred);
    if (hit) return hit;
  }
  return null;
}

const byIdBase = {};
for (const id of [
  "whatsNewBanner", "registrationBanner", "serverRestartBanner", "globalTrustAlertBanner",
  "readonlyModeBanner", "panel-overview", "panel-graphs", "inspectorDialog", "inspectorBody",
  "inspectorTitle", "inspectorBadges", "toastStack"
]) {
  const el = makeElement(id.includes("Dialog") ? "dialog" : "div");
  el.id = id;
  el.hidden = true;
  byIdBase[id] = el;
}

const byId = new Proxy(byIdBase, {
  get(target, prop) {
    if (typeof prop !== "string") return target[prop];
    if (!Object.prototype.hasOwnProperty.call(target, prop)) {
      const el = makeElement("div");
      el.id = prop;
      target[prop] = el;
    }
    return target[prop];
  },
});

const store = {};
const localStorageMock = {
  getItem(k) { return Object.prototype.hasOwnProperty.call(store, k) ? store[k] : null; },
  setItem(k, v) { store[k] = String(v); },
  removeItem(k) { delete store[k]; },
};

const enCat = JSON.parse(fs.readFileSync("framework/site_assets/i18n/en.json", "utf8"));
const localesMeta = JSON.parse(fs.readFileSync("framework/site_assets/i18n/locales.json", "utf8"));

const requests = [];
let mockWritable = true;
let mockPreflight = { mode: "deep", block_on: "warn_only" };

const fetchMock = async (url, opts) => {
  const method = (opts && opts.method) || "GET";
  const bodyObj = opts && opts.body ? JSON.parse(opts.body) : null;
  requests.push({ url, method, headers: (opts && opts.headers) || {}, bodyObj });
  if (url === "/api/settings" && method === "GET") {
    return {
      ok: true,
      status: 200,
      json: async () => ({
        provider: "local",
        model: "cns-local",
        source: "local",
        providers: [{ id: "local", label: "Local", requires_key: false, default_model: "cns-local" }],
        preflight: mockPreflight,
      }),
    };
  }
  if (url === "/api/settings" && method === "POST") {
    mockPreflight = bodyObj.preflight || mockPreflight;
    return {
      ok: true,
      status: 200,
      json: async () => ({
        ok: true,
        settings: {
          provider: "local",
          provider_label: "Local",
          model: "cns-local",
          source: "repo",
          providers: [{ id: "local", label: "Local", requires_key: false, default_model: "cns-local" }],
          preflight: mockPreflight,
        },
      }),
    };
  }
  if (url === "/api/card/dirty-diff/triage" && method === "POST") {
    return {
      ok: true,
      status: 200,
      json: async () => ({
        ok: true,
        snapshot_id: "EPIC_001_TST__S1-01__epoch2",
        triage: {
          status: bodyObj.status,
          triaged_by: "owner",
          triaged_at: "2026-12-16T12:00:00Z",
          note: "",
        },
      }),
    };
  }
  return { ok: true, status: 200, json: async () => ({ ok: true }) };
};

const runtimeObj = {
  live_api: "/api/snapshot.json",
  writable: true,
  csrf_token: "csrf-v240-secret",
  dirty_diff_api: "/api/card/dirty-diff",
  dirty_diff_triage_api: "/api/card/dirty-diff/triage",
  settings_api: "/api/settings",
  cns_version: "2.4.0",
};

const windowObj = {
  __EOS_SNAPSHOT__: {
    meta: { repo_id: "demo", repo_name: "Demo", cns_version: "2.4.0", counts: { epics: 1, done: 0 } },
    whats_new: {
      version: "2.4.0",
      headline: "SwarmCNS v2.4.0",
      highlights: ["Coherence Gate", "Provenance Coverage"],
      release_url: "https://github.com/swarmcns/swarmcns/releases/tag/v2.4.0",
    },
    epics: [{ id: "EPIC_001_TST", title: "Starter", health: "active" }],
    items: [],
    streams: [],
    decisions: [],
    knowledge: {
      nodes: [],
      edges: [],
      coverage: {
        ok: true,
        coverage_pct: 75.0,
        linked_count: 3,
        outputs_total: 4,
        stale_links: 1,
        unlinked_total: 1,
        unlinked_tail: [
          {
            uid: "EPIC_001_TST/S1-02",
            kind: "card",
            title: "Unanchored card",
            reasons: ["no_provenance_anchor"],
          },
        ],
      },
    },
    audit: {},
  },
  __EOS_LIVE_API__: "/api/snapshot.json",
  __EOS_RUNTIME__: runtimeObj,
  __EOS_I18N_META__: localesMeta,
  __EOS_I18N_EN__: enCat,
  __EOS_I18N_BUNDLES__: { en: enCat },
  location: { hash: "#overview", search: "", pathname: "/", href: "http://127.0.0.1:8765/" },
  history: { replaceState() {} },
  matchMedia: () => ({ matches: false, addEventListener() {} }),
  addEventListener() {},
  localStorage: localStorageMock,
  sessionStorage: localStorageMock,
  fetch: fetchMock,
};

const bodyEl = makeElement("body");
const documentObj = {
  body: bodyEl,
  activeElement: bodyEl,
  hidden: false,
  documentElement: { lang: "en-US", dir: "ltr", setAttribute() {} },
  title: "",
  getElementById(id) {
    // Search rendered inspector / settings trees as well as top-level map
    for (const rootId of ["settingsPreflightMount", "inspectorBody"]) {
      if (byIdBase[rootId]) {
        const hit = findNode(byIdBase[rootId], (n) => n.id === id);
        if (hit) return hit;
      }
    }
    return byId[id];
  },
  querySelector() { return null; },
  querySelectorAll() { return []; },
  createElement(tag) { return makeElement(tag); },
  createTextNode(txt) { return { textContent: String(txt || "") }; },
  addEventListener() {},
};

const ctx = {
  module: { exports: {} },
  window: windowObj,
  document: documentObj,
  navigator: { languages: ["en-US"], language: "en-US" },
  HTMLDialogElement: { prototype: { closedBy: "any" } },
  localStorage: localStorageMock,
  sessionStorage: localStorageMock,
  fetch: fetchMock,
  console,
  setTimeout,
  clearTimeout,
  setInterval() { return 1; },
  clearInterval() {},
  URL,
  Intl,
  Date,
  Math,
  JSON,
  Object,
  Array,
  String,
  Number,
  Boolean,
  Set,
  Map,
  RegExp,
};
ctx.globalThis = ctx;

vm.runInNewContext(fs.readFileSync("framework/site_assets/app.js", "utf8"), ctx);
const api = ctx.module.exports;

(async () => {
  // 1. Reclaim Snapshot Provenance & Triage UI (Writable + Read-only)
  const diffHost = makeElement("div");
  const snapPayload = {
    ok: true,
    source: "reclaim_snapshot",
    epic_id: "EPIC_001_TST",
    card_id: "S1-01",
    snapshot_id: "EPIC_001_TST__S1-01__epoch2",
    claim_epoch: 2,
    total_files: 1,
    shown_files: 1,
    files: [{ path: "src/app.py", status: "M", added: 3, removed: 1, diff_lines: ["+ok"] }],
    diff_text: "+ok",
    provenance: {
      previous_owner: "worker-alpha",
      reclaimed_by: "coordinator",
      liveness_status: "stale",
      last_verify_passed: true,
      head_sha: "abcdef1234567890",
    },
    triage: { status: "pending", triaged_by: null, triaged_at: null, note: "" },
  };
  api.renderDirtyDiffDom(diffHost, snapPayload, { epic_id: "EPIC_001_TST", id: "S1-01" });
  const provStrip = findNode(diffHost, (n) => n.id === "dirtyDiffProvenanceStrip");
  assert.ok(provStrip, "Provenance strip must render");
  assert.ok(provStrip.textContent.includes("worker-alpha"));
  assert.ok(provStrip.textContent.includes("coordinator"));
  assert.ok(provStrip.textContent.includes("stale"));
  assert.ok(provStrip.textContent.includes("abcdef12"));
  const headCode = findNode(provStrip, (n) => n.tagName === "CODE");
  assert.strictEqual(headCode.getAttribute("dir"), "ltr");

  const keepBtn = findNode(diffHost, (n) => n.id === "dirtyDiffKeepBtn");
  const discardBtn = findNode(diffHost, (n) => n.id === "dirtyDiffDiscardBtn");
  const triageBadge = findNode(diffHost, (n) => n.id === "dirtyDiffTriageBadge");
  assert.strictEqual(keepBtn.disabled, false);
  assert.strictEqual(discardBtn.disabled, false);
  assert.strictEqual(triageBadge.textContent, enCat["inspector.dirty_diff_triage_pending"]);

  keepBtn.click();
  await new Promise((r) => setTimeout(r, 20));
  const triagePost = requests.find((r) => r.url === "/api/card/dirty-diff/triage" && r.bodyObj.status === "kept");
  assert.ok(triagePost, "Keep Patch must POST to dirty_diff_triage_api");
  assert.strictEqual(triagePost.headers["X-SwarmCNS-CSRF"], "csrf-v240-secret");
  assert.strictEqual(triageBadge.textContent, enCat["inspector.dirty_diff_triage_kept"]);
  assert.ok(triageBadge.className.includes("pill-ready"));

  // Read-only disables Keep/Discard buttons cleanly
  runtimeObj.writable = false;
  const roDiffHost = makeElement("div");
  api.renderDirtyDiffDom(roDiffHost, { latest_snapshot: snapPayload, ok: false, decision: "unavailable_missing" }, { epic_id: "EPIC_001_TST", id: "S1-01" });
  assert.strictEqual(findNode(roDiffHost, (n) => n.id === "dirtyDiffKeepBtn").disabled, true);
  assert.strictEqual(findNode(roDiffHost, (n) => n.id === "dirtyDiffDiscardBtn").disabled, true);
  runtimeObj.writable = true;

  // 2. Preflight Coherence Gate Settings Section (hydrated via GET /api/settings via openSettingsModal)
  await api.openSettingsModal();
  const pfMount = byId.settingsPreflightMount;
  const pfModeSel = findNode(pfMount, (n) => n.id === "settingsPreflightMode");
  const pfBlockSel = findNode(pfMount, (n) => n.id === "settingsPreflightBlockOn");
  const pfForm = findNode(pfMount, (n) => n.id === "settingsPreflightForm");
  assert.ok(requests.some((r) => r.url === "/api/settings" && r.method === "GET"), "openSettingsModal must fetch GET /api/settings");
  assert.ok(pfModeSel && pfBlockSel && pfForm, "Preflight controls must render inside openSettingsModal");
  assert.strictEqual(pfModeSel.value, "deep");
  assert.strictEqual(pfBlockSel.value, "warn_only");
  assert.strictEqual(pfModeSel.disabled, false);

  pfModeSel.value = "off";
  pfBlockSel.value = "hard_only";
  pfForm.dispatchEvent({ type: "submit" });
  await new Promise((r) => setTimeout(r, 20));
  const pfPost = requests.find((r) => r.url === "/api/settings" && r.bodyObj && r.bodyObj.preflight);
  assert.ok(pfPost, "Preflight save must POST /api/settings");
  assert.strictEqual(pfPost.headers["X-SwarmCNS-CSRF"], "csrf-v240-secret");
  assert.deepStrictEqual(pfPost.bodyObj, { scope: "repo", preflight: { mode: "off", block_on: "hard_only" } });

  runtimeObj.writable = false;
  api.renderPreflightSettingsSection(pfMount);
  assert.strictEqual(findNode(pfMount, (n) => n.id === "settingsPreflightMode").disabled, true);
  assert.strictEqual(findNode(pfMount, (n) => n.id === "settingsPreflightBlockOn").disabled, true);
  runtimeObj.writable = true;

  // 3. Knowledge Provenance Coverage & Unlinked Tail
  const kgHost = makeElement("div");
  api.renderKnowledge(kgHost);
  assert.ok(kgHost.innerHTML.includes("kgProvenanceCoverageBar"), "Coverage bar must render");
  assert.ok(kgHost.innerHTML.includes("75% (3/4 linked)"), "Coverage summary pill must render");
  assert.ok(kgHost.innerHTML.includes("kgUnlinkedTailDetails"), "Unlinked tail collapsible details must render");
  assert.ok(kgHost.innerHTML.includes('<code dir="ltr">EPIC_001_TST/S1-02</code>'), "UID must have dir=ltr");
  assert.ok(kgHost.innerHTML.includes("no_provenance_anchor"), "Reason must render");

  // 100% coverage renders clean empty message and hides table
  api.setTestSnapshot({
    ...windowObj.__EOS_SNAPSHOT__,
    knowledge: {
      nodes: [],
      edges: [],
      coverage: { ok: true, coverage_pct: 100, linked_count: 4, outputs_total: 4, stale_links: 0, unlinked_total: 0, unlinked_tail: [] },
    },
  });
  api.renderKnowledge(kgHost);
  assert.ok(kgHost.innerHTML.includes("kgCoverageCleanMsg"), "100% clean message must render");
  assert.strictEqual(kgHost.innerHTML.includes("kgUnlinkedTailDetails"), false);

  // 4. Single-Banner Cap & Unified cns_jit_hints_v1 Dismissal Helper
  api.setTestSnapshot(windowObj.__EOS_SNAPSHOT__);
  api.syncAdvisoryBanners();
  // Priority: whatsNew > registration > onboarding -> only whatsNew visible initially
  assert.strictEqual(api.getActiveAdvisoryBanner(), "whats_new");
  assert.strictEqual(byIdBase.whatsNewBanner.hidden, false);
  assert.strictEqual(byIdBase.registrationBanner.hidden, true);
  api.renderOverview();
  assert.strictEqual(byIdBase["panel-overview"].innerHTML.includes("overviewOnboardingCard"), false);

  // Dismiss whatsNew -> writes cns_jit_hints_v1 + legacy key, promotes registration
  api.dismissWhatsNewBanner("2.4.0");
  const hints1 = JSON.parse(store.cns_jit_hints_v1);
  assert.strictEqual(hints1.whats_new_version, "2.4.0");
  assert.strictEqual(store.cns_whats_new_dismissed_version, "2.4.0");
  assert.strictEqual(api.getActiveAdvisoryBanner(), "registration");
  assert.strictEqual(byIdBase.whatsNewBanner.hidden, true);
  assert.strictEqual(byIdBase.registrationBanner.hidden, false);
  api.renderOverview();
  assert.strictEqual(byIdBase["panel-overview"].innerHTML.includes("overviewOnboardingCard"), false);

  // Dismiss registration -> promotes onboarding
  await api.setRegistrationBannerDismissed(true, { persist: false });
  const hints2 = JSON.parse(store.cns_jit_hints_v1);
  assert.strictEqual(hints2.registration_dismissed, true);
  assert.strictEqual(store["cns-registration-banner-dismissed"], "1");
  assert.strictEqual(api.getActiveAdvisoryBanner(), "onboarding");
  assert.strictEqual(byIdBase.registrationBanner.hidden, true);
  api.renderOverview();
  assert.strictEqual(byIdBase["panel-overview"].innerHTML.includes("overviewOnboardingCard"), true);

  // Dismiss onboarding -> 0 non-critical banners visible
  api.dismissJitHint("onboarding", true);
  const hints3 = JSON.parse(store.cns_jit_hints_v1);
  assert.strictEqual(hints3.onboarding_dismissed, true);
  assert.strictEqual(store.cns_onboarding_dismissed, "1");
  assert.strictEqual(api.getActiveAdvisoryBanner(), null);
  api.renderOverview();
  assert.strictEqual(byIdBase["panel-overview"].innerHTML.includes("overviewOnboardingCard"), false);

  // Critical serverRestart banner always shows regardless of advisory dismissals
  api.showServerRestartBanner({ mode: "csrf" });
  assert.strictEqual(byIdBase.serverRestartBanner.hidden, false);

  // Legacy key backward compatibility check
  delete store.cns_jit_hints_v1;
  api.state.tokenAdvisoryDismissed = false;
  store.cns_token_advisory_dismissed = "1";
  assert.strictEqual(api.isJitHintDismissed("token_advisory"), true);
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
"""
    _run_node(node_script)


def test_http_settings_preflight_and_dirty_diff_triage_endpoints(tmp_path: Path) -> None:
    repo = _init_test_repo(tmp_path / "srv_v240")
    cns_diff.save_reclaim_diff_snapshot(
        repo,
        epic_id="EPIC_001_TST",
        card_id="S1-01",
        claim_epoch=1,
        diff_payload={
            "ok": True,
            "worktree": str(repo),
            "branch": "main",
            "files": [{"path": "README.md", "status": "M", "added": 1, "removed": 0, "diff_lines": ["+# updated"]}],
            "diff_text": "+# updated",
        },
        provenance={"previous_owner": "worker-1", "reclaimed_by": "coordinator", "liveness_status": "dead"},
    )

    srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic)
    try:
        csrf_hdr = {"X-SwarmCNS-CSRF": srv.cns_csrf_token}

        # GET /api/settings returns preflight defaults
        st_get, data_get = _dispatch(srv, "GET", "/api/settings")
        assert st_get == 200
        assert data_get["preflight"] == {"mode": "light", "block_on": "hard_only"}

        # Missing CSRF rejected 403 on POST /api/settings & POST /api/card/dirty-diff/triage
        st_no_csrf, _ = _dispatch(
            srv,
            "POST",
            "/api/settings",
            body={"scope": "repo", "preflight": {"mode": "deep", "block_on": "warn_only"}},
        )
        assert st_no_csrf == 403

        st_triage_no_csrf, _ = _dispatch(
            srv,
            "POST",
            "/api/card/dirty-diff/triage",
            body={"epic_id": "EPIC_001_TST", "card_id": "S1-01", "status": "kept"},
        )
        assert st_triage_no_csrf == 403

        # Valid POST /api/settings updates preflight config
        st_post, data_post = _dispatch(
            srv,
            "POST",
            "/api/settings",
            headers=csrf_hdr,
            body={"scope": "repo", "preflight": {"mode": "deep", "block_on": "warn_only"}},
        )
        assert st_post == 200
        assert data_post["ok"] is True
        assert data_post["settings"]["preflight"] == {"mode": "deep", "block_on": "warn_only"}

        _, data_get2 = _dispatch(srv, "GET", "/api/settings")
        assert data_get2["preflight"] == {"mode": "deep", "block_on": "warn_only"}

        # Valid POST /api/card/dirty-diff/triage updates triage status
        st_tr, data_tr = _dispatch(
            srv,
            "POST",
            "/api/card/dirty-diff/triage",
            headers=csrf_hdr,
            body={"epic_id": "EPIC_001_TST", "card_id": "S1-01", "status": "kept"},
        )
        assert st_tr == 200
        assert data_tr["ok"] is True
        assert data_tr["triage"]["status"] == "kept"

        snap_after = cns_diff.load_reclaim_diff_snapshot(repo, epic_id="EPIC_001_TST", card_id="S1-01")
        assert snap_after is not None
        assert snap_after["triage"]["status"] == "kept"
    finally:
        srv.server_close()

    # Read-only server blocks both mutating endpoints (405)
    srv_ro = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=False, epic_mod=epic)
    try:
        ro_hdr = {"X-SwarmCNS-CSRF": srv_ro.cns_csrf_token}
        st_ro_set, _ = _dispatch(
            srv_ro,
            "POST",
            "/api/settings",
            headers=ro_hdr,
            body={"scope": "repo", "preflight": {"mode": "off", "block_on": "hard_only"}},
        )
        assert st_ro_set == 405

        st_ro_tr, _ = _dispatch(
            srv_ro,
            "POST",
            "/api/card/dirty-diff/triage",
            headers=ro_hdr,
            body={"epic_id": "EPIC_001_TST", "card_id": "S1-01", "status": "discarded"},
        )
        assert st_ro_tr == 405
    finally:
        srv_ro.server_close()
