"""Comprehensive automated tests for EOS v1.1.0 14-language i18n, RTL,
pop-out tabs, HTTP catalog security/caching, offline static build, Node runtime
execution, and installer/global trusted packaging (EPIC_016_I18 S4-01).
"""

from __future__ import annotations

import hashlib
import http.client
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
ASSETS_DIR = FRAMEWORK / "site_assets"
I18N_DIR = ASSETS_DIR / "i18n"

if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import eos_site  # noqa: E402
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
RTL_LOCALES = frozenset({"ar", "he"})
ALLOWED_UNUSED_EN_PREFIXES = ("status.", "modules.")
BIDI_TROJAN_CODEPOINTS = frozenset(range(0x202A, 0x202F)) | frozenset(range(0x2066, 0x206A))
EXTERNAL_CDN_MARKERS = (
    "https://cdn",
    "http://cdn",
    "fonts.googleapis",
    "unpkg.com",
    "jsdelivr",
    "cdnjs",
)
LOCAL_PATH_RE = re.compile(r"(?:/Users/[A-Za-z0-9._-]+/|/home/[A-Za-z0-9._-]+/)")
PLACEHOLDER_RE = re.compile(r"\{[a-zA-Z0-9_]+\}")


def _load_script_module(name: str) -> Any:
    path = ROOT / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def _init_test_repo(repo: Path, *, repo_id: str = "i18n-test-repo") -> Path:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "tester@example.com")
    _git(repo, "config", "user.name", "Tester")
    eos_dir = repo / "eos"
    eos_dir.mkdir(exist_ok=True)
    (eos_dir / "eos_repo_config.yaml").write_text(
        f"repo_id: {repo_id}\n"
        "approval_authority: Owner\n"
        "worktree:\n  enabled: false\n"
        "validate:\n  worktree_check: false\n",
        encoding="utf-8",
    )
    (repo / "README.md").write_text(f"# {repo_id}\n", encoding="utf-8")
    epic.init_epic(repo / "specs" / "EPIC_001_TST", "EPIC_001_TST", "Test Epic", light=True)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "init")
    return repo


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


# ---------------------------------------------------------------------------
# 1. 14-Locale Catalog Parity & Quality
# ---------------------------------------------------------------------------


def test_locales_metadata_exact_14_and_directions() -> None:
    meta_path = I18N_DIR / "locales.json"
    assert meta_path.is_file()
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    assert isinstance(meta, list)
    assert len(meta) == 14
    codes = [item["code"] for item in meta]
    assert tuple(codes) == EXPECTED_LOCALES

    for item in meta:
        code = item["code"]
        expected_dir = "rtl" if code in RTL_LOCALES else "ltr"
        assert item["direction"] == expected_dir, f"{code} direction mismatch"
        assert isinstance(item.get("nativeName"), str) and item["nativeName"].strip()
        assert isinstance(item.get("englishName"), str) and item["englishName"].strip()
        assert isinstance(item.get("bcp47"), str) and item["bcp47"].strip()


def test_all_14_catalogs_key_placeholder_parity_and_safety() -> None:
    en_path = I18N_DIR / "en.json"
    en_raw = en_path.read_text(encoding="utf-8")
    en_cat = json.loads(en_raw)
    assert isinstance(en_cat, dict) and len(en_cat) > 0
    en_keys = list(en_cat.keys())
    assert en_keys == sorted(en_keys), "en.json keys must be sorted"

    for code in EXPECTED_LOCALES:
        cat_path = I18N_DIR / f"{code}.json"
        assert cat_path.is_file(), f"Missing locale catalog: {cat_path}"
        raw_text = cat_path.read_text(encoding="utf-8")

        # Zero BiDi Trojan Source control chars, CDN URLs, or machine-local paths
        trojan_hits = [hex(ord(ch)) for ch in raw_text if ord(ch) in BIDI_TROJAN_CODEPOINTS]
        assert not trojan_hits, f"BiDi Trojan Source char(s) {trojan_hits} in {code}.json"
        lowered = raw_text.lower()
        for cdn in EXTERNAL_CDN_MARKERS:
            assert cdn not in lowered, f"External CDN marker {cdn!r} in {code}.json"
        assert not LOCAL_PATH_RE.search(raw_text), f"Machine-local path found in {code}.json"

        cat = json.loads(raw_text)
        assert isinstance(cat, dict)
        keys = list(cat.keys())
        assert keys == sorted(keys), f"{code}.json keys must be sorted"

        missing = sorted(set(en_keys) - set(keys))
        extra = sorted(set(keys) - set(en_keys))
        assert missing == [] and extra == [], f"{code}.json key drift: missing={missing}, extra={extra}"
        assert keys == en_keys

        empty_keys = [k for k in en_keys if not isinstance(cat[k], str) or not cat[k].strip()]
        assert empty_keys == [], f"{code}.json has empty values: {empty_keys}"

        for k in en_keys:
            en_tokens = sorted(PLACEHOLDER_RE.findall(en_cat[k]))
            loc_tokens = sorted(PLACEHOLDER_RE.findall(cat[k]))
            assert loc_tokens == en_tokens, (
                f"Placeholder mismatch in {code}.json[{k!r}]: expected {en_tokens}, got {loc_tokens}"
            )


def test_en_catalog_parity_with_index_html_and_app_js() -> None:
    en_cat = json.loads((I18N_DIR / "en.json").read_text(encoding="utf-8"))
    en_keys = set(en_cat.keys())

    html_text = (ASSETS_DIR / "index.html").read_text(encoding="utf-8")
    js_text = (ASSETS_DIR / "app.js").read_text(encoding="utf-8")

    html_keys = set(re.findall(r'data-i18n(?:-[a-z-]+)?="([^"]+)"', html_text))
    js_keys = set(re.findall(r'\bt\(\s*"([^"]+)"', js_text))
    used_keys = html_keys | js_keys

    missing = sorted(used_keys - en_keys)
    assert missing == [], f"Keys referenced in index.html/app.js missing from en.json: {missing}"

    orphan_candidates = sorted(en_keys - used_keys)
    unexpected_orphans = [
        k for k in orphan_candidates if not k.startswith(ALLOWED_UNUSED_EN_PREFIXES)
    ]
    assert unexpected_orphans == [], f"Unexpected unused keys in en.json: {unexpected_orphans}"


def test_non_english_translation_coverage_and_zh_variants_differ() -> None:
    en_cat = json.loads((I18N_DIR / "en.json").read_text(encoding="utf-8"))
    total = len(en_cat)
    assert total > 0

    for code in EXPECTED_LOCALES:
        if code == "en":
            continue
        cat = json.loads((I18N_DIR / f"{code}.json").read_text(encoding="utf-8"))
        same_as_en = sum(1 for k, v in en_cat.items() if cat[k] == v)
        same_ratio = same_as_en / total
        translated_ratio = 1.0 - same_ratio
        assert translated_ratio >= 0.90, (
            f"{code}.json translates only {translated_ratio:.1%} ({total - same_as_en}/{total})"
        )
        assert same_ratio < 0.10, f"{code}.json identical-to-English ratio {same_ratio:.1%} >= 10%"

    zh_cat = json.loads((I18N_DIR / "zh.json").read_text(encoding="utf-8"))
    zhtw_cat = json.loads((I18N_DIR / "zh-TW.json").read_text(encoding="utf-8"))
    diff_count = sum(1 for k in en_cat if zh_cat[k] != zhtw_cat[k])
    diff_ratio = diff_count / total
    assert diff_ratio >= 0.70, f"zh.json vs zh-TW.json differ on only {diff_ratio:.1%} (< 70%)"


def test_i18n_locales_json_and_widget_hygiene() -> None:
    locales_raw = (I18N_DIR / "locales.json").read_text(encoding="utf-8")
    widget_raw = (ASSETS_DIR / "eos-widget.js").read_text(encoding="utf-8")
    for label, text in (("locales.json", locales_raw), ("eos-widget.js", widget_raw)):
        trojan_hits = [hex(ord(ch)) for ch in text if ord(ch) in BIDI_TROJAN_CODEPOINTS]
        assert not trojan_hits, f"BiDi Trojan Source char(s) {trojan_hits} in {label}"
        lowered = text.lower()
        for cdn in EXTERNAL_CDN_MARKERS:
            assert cdn not in lowered, f"External CDN marker {cdn!r} in {label}"
        assert not LOCAL_PATH_RE.search(text), f"Machine-local path found in {label}"


# ---------------------------------------------------------------------------
# 2. HTTP Server /api/i18n/<locale>.json Security & Caching
# ---------------------------------------------------------------------------


def test_http_server_i18n_endpoints_caching_traversal_and_live_html(tmp_path: Path) -> None:
    repo = _init_test_repo(tmp_path / "srv_repo", repo_id="srv-i18n")
    srv = eos_site.create_live_server(repo, host="127.0.0.1", port=0, writable=False, epic_mod=epic)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    host, port = srv.server_address[:2]

    def _get(path: str, headers: dict[str, str] | None = None) -> tuple[int, dict[str, str], bytes]:
        conn = http.client.HTTPConnection(host, port, timeout=5)
        try:
            conn.request("GET", path, headers=headers or {})
            resp = conn.getresponse()
            body = resp.read()
            hdrs = {k.lower(): v for k, v in resp.getheaders()}
            return resp.status, hdrs, body
        finally:
            conn.close()

    try:
        en_expected = json.loads((I18N_DIR / "en.json").read_text(encoding="utf-8"))
        en_keys = set(en_expected.keys())

        # All 14 locales return 200, utf-8 JSON, ETag, and 304 on If-None-Match
        for code in EXPECTED_LOCALES:
            status, hdrs, body = _get(f"/api/i18n/{code}.json")
            assert status == 200, f"/api/i18n/{code}.json returned {status}"
            assert hdrs.get("content-type") == "application/json; charset=utf-8"
            etag = hdrs.get("etag", "")
            assert etag, f"Missing ETag for {code}"
            parsed = json.loads(body.decode("utf-8"))
            assert set(parsed.keys()) == en_keys

            status_304, _, body_304 = _get(f"/api/i18n/{code}.json", headers={"If-None-Match": etag})
            assert status_304 == 304, f"If-None-Match failed for {code}: got {status_304}"
            assert body_304 == b""

        # Invalid / traversal / non-allowlisted paths must all return 404
        for bad_path in (
            "/api/i18n/xx.json",
            "/api/i18n/locales.json",
            "/api/i18n/../index.html",
            "/api/i18n/..%2findex.html",
            "/api/i18n/EN.json",
            "/api/i18n/en.json.json",
            "/api/i18n/en",
        ):
            bad_status, _, _ = _get(bad_path)
            assert bad_status == 404, f"Expected 404 for {bad_path!r}, got {bad_status}"

        # Live HTML checks
        html_status, html_hdrs, html_body = _get("/")
        assert html_status == 200
        assert "text/html" in html_hdrs.get("content-type", "")
        html_text = html_body.decode("utf-8")

        assert "window.__EOS_I18N_META__ =" in html_text
        assert "window.__EOS_I18N_EN__ =" in html_text
        assert 'id="popoutTabBtn"' in html_text

        settings_btn_m = re.search(r'<button[^>]*\bid="settingsBtn"[^>]*>', html_text)
        assert settings_btn_m is not None, "#settingsBtn missing from live HTML"
        assert "hidden" not in settings_btn_m.group(0), "#settingsBtn must not have hidden attribute"

        head_m = re.search(r"<head>(.*?)</head>", html_text, re.S)
        assert head_m is not None
        head_html = head_m.group(1)
        assert 'localStorage.getItem("eos-ui-locale")' in head_html
        assert "document.documentElement.dir" in head_html
        assert "document.documentElement.lang" in head_html
    finally:
        srv.shutdown()
        srv.server_close()
        thread.join(timeout=2)


# ---------------------------------------------------------------------------
# 3. Offline Single-File Static Build
# ---------------------------------------------------------------------------


def test_offline_static_build_embeds_14_bundles_safely_and_parses_in_node(tmp_path: Path) -> None:
    repo = _init_test_repo(tmp_path / "static_repo", repo_id="static-i18n")
    out_dir = tmp_path / "out_site"
    res = eos_site.build_site(repo, out_dir, epic_mod=epic)
    index_path = Path(res["index_path"])
    assert index_path.is_file()
    html_text = index_path.read_text(encoding="utf-8")

    # Zero external CDN URLs
    lowered = html_text.lower()
    for cdn in EXTERNAL_CDN_MARKERS:
        assert cdn not in lowered, f"External CDN marker {cdn!r} leaked into static build"

    # #settingsBtn visible without hidden
    settings_btn_m = re.search(r'<button[^>]*\bid="settingsBtn"[^>]*>', html_text)
    assert settings_btn_m is not None
    assert "hidden" not in settings_btn_m.group(0)

    # Extract injected i18n script blocks and verify safe escaping + Node parsing
    meta_m = re.search(r"<script>window\.__EOS_I18N_META__\s*=\s*(.*?);</script>", html_text, re.S)
    en_m = re.search(r"<script>window\.__EOS_I18N_EN__\s*=\s*(.*?);</script>", html_text, re.S)
    bundles_m = re.search(r"<script>window\.__EOS_I18N_BUNDLES__\s*=\s*(.*?);</script>", html_text, re.S)
    assert meta_m is not None and en_m is not None and bundles_m is not None

    bundles_raw = bundles_m.group(1)
    assert bundles_raw != "null"
    # Verify any literal "</" inside script JSON was escaped as "<\/"
    assert "</" not in bundles_raw, "Unescaped '</' sequence inside __EOS_I18N_BUNDLES__"

    node_script = (
        "const assert = require('assert');\n"
        "const vm = require('vm');\n"
        f"const html = {json.dumps(html_text)};\n"
        "const win = {};\n"
        "for (const name of ['__EOS_I18N_META__', '__EOS_I18N_EN__', '__EOS_I18N_BUNDLES__']) {\n"
        "  const re = new RegExp('<script>window\\\\.' + name + '\\\\s*=\\\\s*([\\\\s\\\\S]*?);</script>');\n"
        "  const m = html.match(re);\n"
        "  assert(m, 'Missing script assignment for ' + name);\n"
        "  vm.runInNewContext('var window = ctxWindow; window.' + name + ' = ' + m[1] + ';', { ctxWindow: win });\n"
        "}\n"
        "assert.strictEqual(win.__EOS_I18N_META__.length, 14);\n"
        f"const expectedCodes = {json.dumps(list(EXPECTED_LOCALES))};\n"
        "assert.deepStrictEqual(Object.keys(win.__EOS_I18N_BUNDLES__), expectedCodes);\n"
        "const enKeys = Object.keys(win.__EOS_I18N_EN__);\n"
        "for (const code of expectedCodes) {\n"
        "  assert.deepStrictEqual(Object.keys(win.__EOS_I18N_BUNDLES__[code]), enKeys);\n"
        "}\n"
        "console.log('STATIC_BUNDLES_OK');\n"
    )
    out = _run_node(node_script)
    assert "STATIC_BUNDLES_OK" in out


# ---------------------------------------------------------------------------
# 4. Node Runtime Execution Tests (app.js, pop-out API, eos-widget.js)
# ---------------------------------------------------------------------------


def test_node_app_js_i18n_runtime_set_locale_settings_and_popout_api() -> None:
    node_script = r'''
const fs = require("fs");
const vm = require("vm");
const assert = require("assert");

const localesMeta = JSON.parse(fs.readFileSync("framework/site_assets/i18n/locales.json", "utf8"));
const enCatalog = JSON.parse(fs.readFileSync("framework/site_assets/i18n/en.json", "utf8"));
const bundles = {};
for (const m of localesMeta) {
  bundles[m.code] = JSON.parse(fs.readFileSync(`framework/site_assets/i18n/${m.code}.json`, "utf8"));
}

function createDomSandbox(opts = {}) {
  const byId = new Map();
  const makeClassList = (el) => ({
    add: (...cls) => {
      const s = new Set(String(el.className || "").split(/\s+/).filter(Boolean));
      cls.forEach((c) => s.add(c));
      el.className = Array.from(s).join(" ");
    },
    remove: (...cls) => {
      const s = new Set(String(el.className || "").split(/\s+/).filter(Boolean));
      cls.forEach((c) => s.delete(c));
      el.className = Array.from(s).join(" ");
    },
    toggle: (c, force) => {
      const s = new Set(String(el.className || "").split(/\s+/).filter(Boolean));
      const has = s.has(c);
      const next = force === undefined ? !has : Boolean(force);
      if (next) s.add(c);
      else s.delete(c);
      el.className = Array.from(s).join(" ");
      return next;
    },
    contains: (c) => String(el.className || "").split(/\s+/).filter(Boolean).includes(c),
  });
  const makeEl = (tag, props = {}) => {
    let htmlBuf = "";
    const el = {
      tagName: String(tag).toUpperCase(),
      id: props.id || "",
      className: props.className || "",
      hidden: Boolean(props.hidden),
      open: false,
      value: "",
      checked: false,
      get innerHTML() { return htmlBuf; },
      set innerHTML(val) {
        htmlBuf = String(val == null ? "" : val);
        const idMatches = htmlBuf.matchAll(/\bid="([^"]+)"/g);
        for (const m of idMatches) {
          if (!byId.has(m[1])) {
            makeEl("div", { id: m[1] });
          }
        }
      },
      textContent: "",
      title: "",
      placeholder: "",
      children: [],
      attrs: {},
      dataset: props.dataset || {},
      style: {},
      scrollTop: 0,
      setAttribute(k, v) {
        this.attrs[k] = String(v);
        if (k === "id") { this.id = String(v); byId.set(this.id, this); }
        if (k === "lang") this.lang = String(v);
        if (k === "dir") this.dir = String(v);
      },
      getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; },
      appendChild(c) { c.parentNode = this; this.children.push(c); if (c.id) byId.set(c.id, c); return c; },
      remove() { if (this.id) byId.delete(this.id); },
      insertBefore(c) { this.children.push(c); if (c.id) byId.set(c.id, c); return c; },
      addEventListener() {},
      showModal() { this.open = true; },
      close() { this.open = false; },
      focus() {},
      scrollIntoView() {},
      closest() { return null; },
      querySelectorAll() { return []; },
      querySelector(sel) {
        if (typeof sel === "string" && sel.startsWith("#")) {
          return byId.get(sel.slice(1)) || null;
        }
        return null;
      },
      getBoundingClientRect() { return { left: 0, top: 0, right: 800, bottom: 600 }; },
    };
    Object.assign(el, props);
    el.classList = makeClassList(el);
    if (el.id) byId.set(el.id, el);
    return el;
  };

  const root = makeEl("html", { lang: "en-US", dir: "ltr" });
  const body = makeEl("body");
  root.appendChild(body);
  const metaTheme = makeEl("meta", { name: "color-scheme", content: "system" });
  const tabsBar = makeEl("div", { className: "tabs-bar" });
  const navTabs = makeEl("nav", { className: "tabs" });
  for (const t of ["overview", "kanban", "epics", "graphs", "audit", "chronology"]) {
    navTabs.appendChild(makeEl("button", { id: `tab-${t}`, className: "tab-btn", dataset: { tab: t } }));
  }
  navTabs.appendChild(makeEl("button", { id: "tab-board", className: "tab-btn", dataset: { tab: "board" }, hidden: true }));
  tabsBar.appendChild(navTabs);
  tabsBar.appendChild(makeEl("button", { id: "tabCollapseAllBtn" }));
  tabsBar.appendChild(makeEl("button", { id: "popoutTabBtn" }));
  body.appendChild(tabsBar);

  const mainEl = makeEl("main", { className: "main" });
  for (const p of ["overview", "kanban", "epics", "graphs", "audit", "chronology", "board"]) {
    mainEl.appendChild(makeEl("section", { id: `panel-${p}`, className: "tab-panel" }));
  }
  body.appendChild(mainEl);
  for (const id of [
    "repoTitle", "repoMeta", "count-kanban", "count-epics", "count-graphs", "count-audit", "count-chronology",
    "globalSearch", "globalSearchClear", "globalSearchKbd", "refreshBtn", "autoRefreshWrap", "autoRefreshChk",
    "quickAddBtn", "alertsToggleBtn", "settingsBtn", "chatToggleBtn", "chatCloseBtn", "chatForm", "chatInput",
    "chatFabWrap", "chatFabBtn", "chatFabHideBtn", "inspectorDialog", "inspectorTitle", "inspectorBadges",
    "inspectorBody", "cmdPalette", "cmdPaletteInput", "cmdPaletteList", "cmdPaletteBtn", "exportMenuWrap",
    "exportMenuBtn", "exportDropdown", "toastStack", "topInboxBtn", "topInboxUnreadBadge",
    "portfolioControlsWrap", "portfolioRepoSelect", "portfolioDrawerBtn", "portfolioCountBadge",
    "globalTrustAlertBanner", "serverReloadBtn", "serverRestartBanner",
    "popoutHeaderBar", "popoutRepoName", "popoutTabTitle", "popoutAutoRefreshWrap",
    "popoutAutoRefreshChk", "popoutLiveBadge", "dockBackBtn", "popoutActiveBanner"
  ]) {
    if (!byId.has(id)) body.appendChild(makeEl(id.includes("Dialog") || id === "cmdPalette" ? "dialog" : "div", { id }));
  }

  const store = new Map();
  const win = {
    location: { hash: "#overview", search: opts.search || "", pathname: "/", href: "http://127.0.0.1:8765/" },
    history: { replaceState() {} },
    localStorage: {
      getItem: (k) => (store.has(k) ? store.get(k) : null),
      setItem: (k, v) => store.set(k, String(v)),
      removeItem: (k) => store.delete(k),
    },
    matchMedia: () => ({ matches: false, addEventListener() {} }),
    __EOS_SNAPSHOT__: {
      meta: { repo_id: "demo-repo", repo_name: "Demo Repo", counts: {}, enabled_modules: ["lean", "experiments"] },
      streams: [],
      epics: [],
      items: [],
      decisions: [],
      owner_inbox: [],
      dag: { nodes: [], edges: [] },
      knowledge: { nodes: [], edges: [] },
      audit: { stale_evidence: [], awaiting_owner: [], overdue_ledger: [], parse_errors: [] },
    },
    __EOS_RUNTIME__: {
      live_api: null,
      writable: false,
      settings_api: false,
      csrf_token: null,
    },
    __EOS_I18N_META__: localesMeta,
    __EOS_I18N_EN__: enCatalog,
    __EOS_I18N_BUNDLES__: bundles,
    addEventListener() {},
  };
  const doc = {
    body,
    documentElement: root,
    title: "",
    hidden: false,
    activeElement: body,
    getElementById: (id) => byId.get(id) || null,
    createElement: (tag) => makeEl(tag),
    querySelector: (sel) => {
      if (sel === 'meta[name="color-scheme"]') return metaTheme;
      if (sel === ".tabs-bar") return tabsBar;
      if (sel === "main.main") return mainEl;
      return null;
    },
    querySelectorAll: () => [],
    addEventListener() {},
  };
  const nav = opts.navigator || { languages: ["en-US"], language: "en-US" };
  const sandbox = {
    window: win,
    document: doc,
    navigator: nav,
    localStorage: win.localStorage,
    history: win.history,
    HTMLDialogElement: function () {},
    AbortController,
    ResizeObserver: class { observe() {} disconnect() {} },
    URL,
    Blob,
    URLSearchParams,
    Intl,
    Map,
    Set,
    Array,
    Object,
    Number,
    String,
    Boolean,
    Math,
    Date,
    RegExp,
    JSON,
    Promise,
    Error,
    setTimeout,
    clearTimeout,
    setInterval: () => 1,
    clearInterval: () => {},
    requestAnimationFrame: () => 1,
    cancelAnimationFrame: () => {},
    console,
    module: { exports: {} },
  };
  sandbox.HTMLDialogElement.prototype = { closedBy: "any" };
  sandbox.globalThis = sandbox;
  vm.runInNewContext(fs.readFileSync("framework/site_assets/app.js", "utf8"), sandbox);
  return { app: sandbox.module.exports, win, doc, byId, store };
}

async function main() {
  const { app, doc, byId, store } = createDomSandbox({ navigator: { languages: ["fr-CA", "en-US"], language: "fr-CA" } });
  const api = app.__EOS_I18N_API__;
  assert(api, "window.__EOS_I18N_API__ must be exported");

  // 1. normalizeLocale across all 14 codes + underscore + Chinese markers + legacy ISO + prototype safety
  for (const m of localesMeta) {
    assert.strictEqual(api.normalizeLocale(m.code), m.code);
    assert.strictEqual(api.normalizeLocale(m.code.toUpperCase()), m.code);
  }
  assert.strictEqual(api.normalizeLocale("fr_FR"), "fr");
  assert.strictEqual(api.normalizeLocale("de_AT"), "de");
  assert.strictEqual(api.normalizeLocale("pt_BR"), "pt");
  assert.strictEqual(api.normalizeLocale("zh-TW"), "zh-TW");
  assert.strictEqual(api.normalizeLocale("zh_TW"), "zh-TW");
  assert.strictEqual(api.normalizeLocale("zh-HK"), "zh-TW");
  assert.strictEqual(api.normalizeLocale("zh-Hant"), "zh-TW");
  assert.strictEqual(api.normalizeLocale("zh-Hant-TW"), "zh-TW");
  assert.strictEqual(api.normalizeLocale("zh-MO"), "zh-TW");
  assert.strictEqual(api.normalizeLocale("zh-CN"), "zh");
  assert.strictEqual(api.normalizeLocale("zh_Hans"), "zh");
  assert.strictEqual(api.normalizeLocale("iw"), "he");
  assert.strictEqual(api.normalizeLocale("iw-IL"), "he");
  assert.strictEqual(api.normalizeLocale("in"), "hi");
  assert.strictEqual(api.normalizeLocale("in-ID"), "hi");
  assert.strictEqual(api.normalizeLocale("__proto__"), "en");
  assert.strictEqual(api.normalizeLocale("constructor"), "en");
  assert.strictEqual(api.normalizeLocale("toString"), "en");
  assert.strictEqual(api.normalizeLocale("xx-ZZ"), "en");
  assert.strictEqual(api.normalizeLocale(null), "en");

  // 2. detectBrowserLocale
  assert.strictEqual(api.detectBrowserLocale(), "fr");
  const nlEnv = createDomSandbox({ navigator: { languages: ["xx-NOPE", "zh_HK", "de"], language: "en" } });
  assert.strictEqual(nlEnv.app.__EOS_I18N_API__.detectBrowserLocale(), "zh-TW");
  const fallbackEnv = createDomSandbox({ navigator: { languages: ["zz-ZZ"], language: "zz" } });
  assert.strictEqual(fallbackEnv.app.__EOS_I18N_API__.detectBrowserLocale(), "en");

  // 3. t() interpolation and fallback (init booted into detected "fr" bundle)
  assert.strictEqual(api.getCurrentLocale(), "fr");
  assert.strictEqual(
    api.t("kanban.delete_empty_confirm", { stream: "alpha" }),
    bundles.fr["kanban.delete_empty_confirm"].replace("{stream}", "alpha")
  );
  await api.setLocale("en");
  assert.strictEqual(
    api.t("kanban.delete_empty_confirm", { stream: "alpha" }),
    "Delete empty custom stream alpha?"
  );
  assert.strictEqual(api.t("kanban.delete_empty_confirm", {}), "Delete empty custom stream {stream}?");
  assert.strictEqual(api.t("nonexistent.key.example", { x: 1 }), "nonexistent.key.example");
  assert.strictEqual(api.t(null), "");
  assert(typeof api.formatLocalizedNumber(12345) === "string" && api.formatLocalizedNumber(12345).length > 0);
  assert(typeof api.formatLocalizedDate("2026-12-08T00:00:00Z") === "string" && api.formatLocalizedDate("2026-12-08T00:00:00Z").length > 0);

  // 4. setLocale("ar") sets dir="rtl", lang="ar" and setLocale("de") sets dir="ltr", lang="de"
  await api.setLocale("ar");
  assert.strictEqual(api.getCurrentLocale(), "ar");
  assert.strictEqual(doc.documentElement.dir, "rtl");
  assert.strictEqual(doc.documentElement.lang, "ar");
  assert.strictEqual(store.get("eos-ui-locale"), "ar");

  await api.setLocale("de");
  assert.strictEqual(api.getCurrentLocale(), "de");
  assert.strictEqual(doc.documentElement.dir, "ltr");
  assert.strictEqual(doc.documentElement.lang, "de");
  assert.strictEqual(store.get("eos-ui-locale"), "de");

  // 5. openSettingsModal renders #settingsLanguageSelect with 14 options even when RUNTIME.settings_api is false
  await app.openSettingsModal();
  const inspBodyHtml = byId.get("inspectorBody").innerHTML;
  assert(inspBodyHtml.includes('id="settingsLanguageSelect"'), "Settings modal must render #settingsLanguageSelect");
  const optionMatches = inspBodyHtml.match(/<option value="([^"]+)"/g) || [];
  assert.strictEqual(optionMatches.length, 14, `Expected 14 language options, got ${optionMatches.length}`);
  for (const m of localesMeta) {
    assert(inspBodyHtml.includes(`<option value="${m.code}"`), `Missing option for ${m.code}`);
  }
  assert(inspBodyHtml.includes(bundles.de["settings.ai_readonly_note"]), "Read-only settings note must appear when settings_api is false");

  // 6. window.__EOS_POPOUT_API__ allowlist & loop-safe BroadcastChannel/sync dedup
  const pop = app.__EOS_POPOUT_API__;
  assert(pop, "window.__EOS_POPOUT_API__ must be exported");
  assert.strictEqual(pop.SYNC_CHANNEL_NAME, "eos-dashboard-sync");
  for (const validTab of ["overview", "kanban", "epics", "graphs", "audit", "chronology", "board", "mod-lean", "module:experiments"]) {
    assert(pop.resolvePopoutTabId(validTab) !== null, `Expected valid popout tab for ${validTab}`);
  }
  assert.strictEqual(pop.resolvePopoutTabId("dag"), "graphs");
  assert.strictEqual(pop.resolvePopoutTabId("knowledge"), "graphs");
  for (const badTab of ["", "unknown", "mod-unknown", "javascript:alert(1)", "../etc", "mod-../x", null]) {
    assert.strictEqual(pop.resolvePopoutTabId(badTab), null, `Expected null for invalid popout tab ${badTab}`);
  }

  // Loop-safe BroadcastChannel/sync dedup
  const ownMsg = pop.broadcastSyncEvent("popout-opened", { tabId: "kanban" });
  assert.strictEqual(pop.handleSyncMessage(ownMsg), false, "Must ignore own sender ID");
  assert.strictEqual(pop.isTabPoppedOut("kanban"), false);

  const extMsg = { id: "win-ext:1", sender: "other-window", type: "popout-opened", repo: "demo-repo", payload: { tabId: "kanban" } };
  assert.strictEqual(pop.handleSyncMessage(extMsg), true);
  assert.strictEqual(pop.isTabPoppedOut("kanban"), true);
  assert.strictEqual(pop.handleSyncMessage(extMsg), false, "Duplicate sync message ID must be deduplicated");
  assert.strictEqual(
    pop.handleSyncMessage({ id: "win-ext:2", sender: "other-window", type: "dock-back", repo: "demo-repo", payload: { tabId: "kanban", focusTab: true } }),
    true
  );
  assert.strictEqual(pop.isTabPoppedOut("kanban"), false);
  pop.closeSyncChannel();

  // Verify ?popout= validation rejects invalid tab and accepts valid tab at startup
  const validPopEnv = createDomSandbox({ search: "?popout=kanban" });
  assert.strictEqual(validPopEnv.byId.get("popoutTabTitle").textContent, "Kanban");
  const badPopEnv = createDomSandbox({ search: "?popout=javascript:alert(1)" });
  assert.strictEqual(badPopEnv.doc.body.classList.contains("eos-popout"), false);

  console.log("NODE_APP_I18N_AND_POPOUT_OK");
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
'''
    out = _run_node(node_script)
    assert "NODE_APP_I18N_AND_POPOUT_OK" in out


def test_eos_widget_js_safe_dom_and_14_locale_rtl_parity() -> None:
    widget_src = (ASSETS_DIR / "eos-widget.js").read_text(encoding="utf-8")
    for forbidden in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write"):
        assert forbidden not in widget_src, f"Forbidden DOM injection API {forbidden!r} in eos-widget.js"

    node_script = rf'''
const fs = require("fs");
const vm = require("vm");
const assert = require("assert");

const EXPECTED_LOCALES = {json.dumps(list(EXPECTED_LOCALES))};
const RTL_LOCALES = new Set(["ar", "he"]);
const widgetSrc = fs.readFileSync("framework/site_assets/eos-widget.js", "utf8");

function makeMockNode(tag) {{
  return {{
    tagName: String(tag).toUpperCase(),
    className: "",
    textContent: "",
    type: "",
    href: "",
    target: "",
    rel: "",
    title: "",
    style: {{}},
    attrs: {{}},
    children: [],
    firstChild: null,
    setAttribute(k, v) {{ this.attrs[k] = String(v); }},
    getAttribute(k) {{ return k in this.attrs ? this.attrs[k] : null; }},
    appendChild(child) {{
      this.children.push(child);
      this.firstChild = this.children[0] || null;
      return child;
    }},
    removeChild(child) {{
      const idx = this.children.indexOf(child);
      if (idx >= 0) this.children.splice(idx, 1);
      this.firstChild = this.children[0] || null;
    }},
    addEventListener() {{}},
  }};
}}

let registeredCtor = null;
class MockHTMLElement {{
  constructor() {{
    this.attrs = {{}};
    this.isConnected = true;
  }}
  attachShadow() {{
    this._mockShadow = makeMockNode("shadow-root");
    return this._mockShadow;
  }}
  setAttribute(k, v) {{ this.attrs[k] = String(v); }}
  getAttribute(k) {{ return k in this.attrs ? this.attrs[k] : null; }}
}}

const sandbox = {{
  HTMLElement: MockHTMLElement,
  customElements: {{
    get: () => undefined,
    define: (_name, ctor) => {{ registeredCtor = ctor; }},
  }},
  document: {{
    createElement: (tag) => makeMockNode(tag),
    createElementNS: (_ns, tag) => makeMockNode(tag),
  }},
  navigator: {{ languages: ["en-US"], language: "en-US" }},
  URL,
  Array,
  Object,
  Number,
  String,
  Boolean,
  Math,
  RegExp,
  Map,
  Set,
  Error,
  console,
}};
sandbox.globalThis = sandbox;
sandbox.window = sandbox;

// Inspect WIDGET_I18N directly by exposing it in a secondary evaluation check
vm.runInNewContext(widgetSrc, sandbox);
assert(registeredCtor, "eos-progress-map custom element must register");

const i18nMatch = widgetSrc.match(/var WIDGET_I18N = (\{{[\s\S]*?\n  \}});/);
assert(i18nMatch, "WIDGET_I18N object must exist in eos-widget.js");
const widgetI18n = vm.runInNewContext("(" + i18nMatch[1] + ")", {{}});
assert.deepStrictEqual(Object.keys(widgetI18n), EXPECTED_LOCALES);

const enWidgetKeys = Object.keys(widgetI18n.en).sort();
const placeholderRe = /\{{[a-zA-Z0-9_]+\}}/g;
for (const code of EXPECTED_LOCALES) {{
  const cat = widgetI18n[code];
  assert.deepStrictEqual(Object.keys(cat).sort(), enWidgetKeys, `WIDGET_I18N key mismatch for ${{code}}`);
  for (const k of enWidgetKeys) {{
    assert(typeof cat[k] === "string" && cat[k].trim().length > 0, `Empty WIDGET_I18N[${{code}}][${{k}}]`);
    const enToks = (widgetI18n.en[k].match(placeholderRe) || []).slice().sort();
    const locToks = (cat[k].match(placeholderRe) || []).slice().sort();
    assert.deepStrictEqual(locToks, enToks, `WIDGET_I18N placeholder mismatch for ${{code}}.${{k}}`);
  }}
  if (code !== "en") {{
    const same = enWidgetKeys.filter((k) => cat[k] === widgetI18n.en[k]).length;
    assert(same / enWidgetKeys.length <= 0.35, `Too many untranslated widget keys in ${{code}}: ${{same}}/${{enWidgetKeys.length}}`);
  }}
}}

// Render element across all 14 locales and verify RTL + translated chrome
const sampleData = {{
  project: {{}},
  velocity: {{ done: 3, total_cards: 6, completion_pct: 50, epics_done: 1, epics_total: 2, in_progress: 1, ready: 1, blocked: 0 }},
  progress_map: {{ nodes: [], edges: [] }},
}};

function collectTexts(node, out = []) {{
  if (node.textContent) out.push(node.textContent);
  for (const c of (node.children || [])) collectTexts(c, out);
  return out;
}}

for (const code of EXPECTED_LOCALES) {{
  const el = new registeredCtor();
  el.setAttribute("locale", code);
  el.connectedCallback();
  el.setData(sampleData);

  const expectedDir = RTL_LOCALES.has(code) ? "rtl" : "ltr";
  assert.strictEqual(el.getAttribute("dir"), expectedDir, `Host dir mismatch for ${{code}}`);
  const shell = el._shadow.children.find((c) => c.className === "eos-shell");
  assert(shell, "Shadow DOM must contain .eos-shell");
  assert.strictEqual(shell.getAttribute("dir"), expectedDir, `Shell dir mismatch for ${{code}}`);
  assert.strictEqual(shell.getAttribute("lang"), code, `Shell lang mismatch for ${{code}}`);

  const texts = collectTexts(shell).join("\n");
  assert(texts.includes(widgetI18n[code].default_title), `Missing translated title for ${{code}}`);
  assert(texts.includes(widgetI18n[code].subway), `Missing translated mode label for ${{code}}`);
}}

console.log("EOS_WIDGET_I18N_OK");
'''
    out = _run_node(node_script)
    assert "EOS_WIDGET_I18N_OK" in out


# ---------------------------------------------------------------------------
# 5. Installer & Global Trusted Packaging Tests
# ---------------------------------------------------------------------------


def test_install_py_packages_14_locales_and_hashes_in_manifest(tmp_path: Path) -> None:
    repo = tmp_path / "consumer_repo"
    repo.mkdir(parents=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "dev@example.com")
    _git(repo, "config", "user.name", "Dev")

    installer = _load_script_module("install")
    target = installer.install(repo)

    installed_i18n = target / "site_assets" / "i18n"
    assert installed_i18n.is_dir()

    manifest_path = target / "EOS_MANIFEST.json"
    assert manifest_path.is_file()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    file_sha256 = manifest.get("file_sha256", {})

    expected_files = ["locales.json"] + [f"{code}.json" for code in EXPECTED_LOCALES]
    for fname in expected_files:
        fpath = installed_i18n / fname
        assert fpath.is_file(), f"Missing installed i18n file: {fpath}"
        rel = f"site_assets/i18n/{fname}"
        assert rel in file_sha256, f"Missing {rel} in EOS_MANIFEST.json"
        expected_sha = hashlib.sha256((I18N_DIR / fname).read_bytes()).hexdigest()
        actual_sha = hashlib.sha256(fpath.read_bytes()).hexdigest()
        assert actual_sha == expected_sha
        assert file_sha256[rel] == actual_sha


def test_install_global_py_packages_14_locales_and_official_manifest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_global_home = tmp_path / "global_eos_home"
    monkeypatch.setenv("EOS_GLOBAL_HOME", str(fake_global_home))

    installer_global = _load_script_module("install_global")
    res = installer_global.install_global_eos()

    trusted_dir = Path(res["trusted_dir"])
    assert trusted_dir == fake_global_home.resolve() / "trusted"
    trusted_i18n = trusted_dir / "site_assets" / "i18n"
    assert trusted_i18n.is_dir()

    manifest_path = Path(res["manifest_path"])
    assert manifest_path.name == "OFFICIAL_MANIFEST.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    file_sha256 = manifest.get("file_sha256", {})

    expected_files = ["locales.json"] + [f"{code}.json" for code in EXPECTED_LOCALES]
    for fname in expected_files:
        fpath = trusted_i18n / fname
        assert fpath.is_file(), f"Missing global trusted i18n file: {fpath}"
        rel = f"site_assets/i18n/{fname}"
        assert rel in file_sha256, f"Missing {rel} in OFFICIAL_MANIFEST.json"
        expected_sha = hashlib.sha256((I18N_DIR / fname).read_bytes()).hexdigest()
        actual_sha = hashlib.sha256(fpath.read_bytes()).hexdigest()
        assert actual_sha == expected_sha
        assert file_sha256[rel] == actual_sha
