"""Tests for EOS v1.9.3 Settings UI: Repository Privacy Posture, 2-line Policy Disclosure,
Out-of-Band Human Privacy Exceptions, 14-Language Localization, RTL Isolation,
Static-Mode Fallback, and Real Backend Integration (EPIC_032_PRV S3-01).
"""

from __future__ import annotations

import io
import json
import os
import re
import shutil
import site
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
ASSETS_DIR = FRAMEWORK / "site_assets"
I18N_DIR = ASSETS_DIR / "i18n"

if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_privacy  # noqa: E402
import cns_site  # noqa: E402
import epic as epic_mod  # noqa: E402
import streams  # noqa: E402

_USER_SITE = str(Path(yaml.__file__).resolve().parent.parent)
PLACEHOLDER_RE = re.compile(r"\{[a-zA-Z0-9_]+\}")
BIDI_TROJAN_CODEPOINTS = frozenset(range(0x202A, 0x202F)) | frozenset(range(0x2066, 0x206A))

NEW_PRIVACY_KEYS = (
    "settings.privacy_banner_label",
    "settings.privacy_endpoint_unreachable",
    "settings.privacy_exc_expires_label",
    "settings.privacy_exc_expires_placeholder",
    "settings.privacy_exc_failed",
    "settings.privacy_exc_fields_required",
    "settings.privacy_exc_form_heading",
    "settings.privacy_exc_granted_toast",
    "settings.privacy_exc_layer0_denied",
    "settings.privacy_exc_reason_label",
    "settings.privacy_exc_reason_placeholder",
    "settings.privacy_exc_rel_path_label",
    "settings.privacy_exc_rel_path_placeholder",
    "settings.privacy_exc_rule_code_label",
    "settings.privacy_exc_rule_code_placeholder",
    "settings.privacy_exc_submit_btn",
    "settings.privacy_exc_submitting",
    "settings.privacy_exception_expires_label",
    "settings.privacy_exception_no_expiry",
    "settings.privacy_exception_revoke_btn",
    "settings.privacy_exception_revoke_failed",
    "settings.privacy_exception_revoked_toast",
    "settings.privacy_exception_revoking",
    "settings.privacy_exceptions_count",
    "settings.privacy_exceptions_empty",
    "settings.privacy_exceptions_excluded_note",
    "settings.privacy_exceptions_live_required",
    "settings.privacy_exceptions_subtitle_pre",
    "settings.privacy_exceptions_title",
    "settings.privacy_layer0_warning",
    "settings.privacy_pin_tampered",
    "settings.privacy_pin_tampered_note",
    "settings.privacy_pin_unpinned",
    "settings.privacy_pin_verified",
    "settings.privacy_posture_local_only_desc",
    "settings.privacy_posture_local_only_label",
    "settings.privacy_posture_private_may_publish_desc",
    "settings.privacy_posture_private_may_publish_label",
    "settings.privacy_posture_private_team_desc",
    "settings.privacy_posture_private_team_label",
    "settings.privacy_posture_public_desc",
    "settings.privacy_posture_public_label",
    "settings.privacy_posture_save_btn",
    "settings.privacy_posture_save_failed",
    "settings.privacy_posture_saved_toast",
    "settings.privacy_posture_saving",
    "settings.privacy_posture_select_label",
    "settings.privacy_readonly_hint",
    "settings.privacy_subtitle",
    "settings.privacy_title",
    "settings.privacy_unpinned_remote_warn",
)


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    orig_pp = os.environ.get("PYTHONPATH", "")
    extra_paths = [p for p in (_USER_SITE, site.getusersitepackages()) if p]
    merged_pp = os.pathsep.join([*extra_paths, *([orig_pp] if orig_pp else [])])
    monkeypatch.setenv("PYTHONPATH", merged_pp)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.delenv("CNS_TRUSTED_RUNTIME", raising=False)
    monkeypatch.delenv("CNS_AGENT_ID", raising=False)
    monkeypatch.setattr(cns_config, "_CONFIG", None)
    cns_board.clear_caches()
    epic_mod.clear_path_caches()
    streams.clear_caches()
    return fake_home


def _git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True)
    return proc.stdout.strip()


def _init_git_repo(tmp_path: Path, name: str = "privacy-ui-repo") -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "tester@example.com")
    _git(repo, "config", "user.name", "Tester")
    _git(repo, "remote", "add", "origin", f"https://github.com/example/{name}.git")
    (repo / ".gitignore").write_text(".eos-local/\n.eos-board/\n", encoding="utf-8")
    (repo / "eos").mkdir(exist_ok=True)
    (repo / "eos" / "cns_repo_config.yaml").write_text(
        yaml.safe_dump({"repo_id": name, "site": {"title": name}}, sort_keys=False),
        encoding="utf-8",
    )
    (repo / "README.md").write_text(f"# {name}\n", encoding="utf-8")
    epic_dir = repo / "specs" / "EPIC_001_PRV"
    epic_mod.init_epic(epic_dir, "EPIC_001_PRV", "Privacy UI Epic", light=True)
    ep = epic_mod.load_epic(epic_dir)
    epic_mod.new_card(ep, "S1-01", "Tracked Sample Card", "S1")
    secret_card = epic_dir / "_cns" / "work" / "S1-02.md"
    secret_card.write_text(
        "---\nid: S1-02\ntitle: Secret Leak Card\nstage: S1\nstatus: todo\n---\n\n"
        + "token=" + "sk-proj-" + "AbCdEfGhIjKlMnOpQrStUvWxYz12345\n",
        encoding="utf-8",
    )
    _git(repo, "add", ".gitignore", "eos/cns_repo_config.yaml", "README.md", "specs/EPIC_001_PRV/_cns/work/S1-01.md")
    _git(repo, "commit", "-m", "init")
    return repo


def _dispatch_site(
    server: Any,
    method: str,
    path: str,
    *,
    body_json: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, Any]]:
    raw_body = json.dumps(body_json).encode("utf-8") if body_json is not None else b""
    req_hdrs: dict[str, str] = {"Host": "127.0.0.1:8765"}
    if body_json is not None:
        req_hdrs["Content-Type"] = "application/json"
        req_hdrs["Content-Length"] = str(len(raw_body))
    if headers:
        req_hdrs.update(headers)
    wbuf = io.BytesIO()
    handler = server.RequestHandlerClass.__new__(server.RequestHandlerClass)
    handler.server = server
    handler.path = path
    handler.command = method
    handler.request_version = "HTTP/1.1"
    handler.headers = req_hdrs
    handler.rfile = io.BytesIO(raw_body)
    handler.wfile = wbuf
    handler.client_address = ("127.0.0.1", 54321)
    status_holder = {"code": 0}

    def _send_response(code: int, message: str | None = None) -> None:
        status_holder["code"] = code

    handler.send_response = _send_response
    handler.send_header = lambda k, v: None
    handler.end_headers = lambda: None
    handler.log_message = lambda *a, **kw: None
    if method == "GET":
        handler.do_GET()
    elif method == "POST":
        handler.do_POST()
    else:
        raise AssertionError(f"Unsupported method {method}")
    payload = json.loads(wbuf.getvalue().decode("utf-8") or "{}")
    return status_holder["code"], payload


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


def test_assets_privacy_hooks_rtl_css_and_zero_unsafe_dom() -> None:
    html_text = (ASSETS_DIR / "index.html").read_text(encoding="utf-8")
    js_text = (ASSETS_DIR / "app.js").read_text(encoding="utf-8")
    css_text = (ASSETS_DIR / "styles.css").read_text(encoding="utf-8")

    assert 'id="settingsBtn"' in html_text
    assert 'id="inspectorDialog"' in html_text
    assert "openDialogSafe" not in js_text and "openDialogSafe" not in html_text
    assert "window.open('file:" not in js_text and 'window.open("file:' not in js_text

    # Privacy Settings JS section hooks & safe DOM (no innerHTML inside renderPrivacySettingsSection)
    idx_start = js_text.index("// --- Repository Privacy Posture & Out-of-Band Human Exceptions ---")
    idx_end = js_text.index("// --- Model & Provider Settings Modal ---", idx_start)
    privacy_js = js_text[idx_start:idx_end]
    for forbidden in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write"):
        assert forbidden not in privacy_js, f"Privacy settings JS must not use {forbidden}"
    assert "settingsPrivacyPanel" in js_text
    assert "/privacy/posture" in privacy_js
    assert "/privacy/exception" in privacy_js
    assert "/privacy/exception-revoke" in privacy_js
    assert "deny_hard_never_commit" in privacy_js

    # CSS hooks for RTL isolation & mobile 390px overflow safety
    for selector in (
        ".settings-privacy-panel",
        ".privacy-settings-card",
        ".privacy-exceptions-card",
        ".privacy-policy-banner-box",
        ".privacy-ltr-code",
        ".privacy-exc-grid",
        '[dir="rtl"] .privacy-card-title-wrap',
    ):
        assert selector in css_text, f"Missing CSS rule {selector!r} in styles.css"
    assert "unicode-bidi: isolate;" in css_text
    assert "overflow-wrap: anywhere;" in css_text


def test_all_14_locales_privacy_keys_parity_placeholders_and_native_translations() -> None:
    locales_meta = json.loads((I18N_DIR / "locales.json").read_text(encoding="utf-8"))
    codes = [m["code"] for m in locales_meta]
    assert len(codes) == 14

    en_cat = json.loads((I18N_DIR / "en.json").read_text(encoding="utf-8"))
    for k in NEW_PRIVACY_KEYS:
        assert k in en_cat and en_cat[k].strip(), f"Missing/empty key {k!r} in en.json"

    for code in codes:
        raw = (I18N_DIR / f"{code}.json").read_text(encoding="utf-8")
        assert not [ch for ch in raw if ord(ch) in BIDI_TROJAN_CODEPOINTS], f"BiDi Trojan char in {code}.json"
        cat = json.loads(raw)
        for k in (*NEW_PRIVACY_KEYS, "topbar.settings_title"):
            assert k in cat and isinstance(cat[k], str) and cat[k].strip(), f"Missing/empty {k!r} in {code}.json"
            assert sorted(PLACEHOLDER_RE.findall(cat[k])) == sorted(PLACEHOLDER_RE.findall(en_cat[k])), (
                f"Placeholder mismatch for {code}.json[{k!r}]"
            )
            if code != "en":
                assert cat[k] != en_cat[k], f"{code}.json[{k!r}] must be natively translated, not English"

    zh_cat = json.loads((I18N_DIR / "zh.json").read_text(encoding="utf-8"))
    zhtw_cat = json.loads((I18N_DIR / "zh-TW.json").read_text(encoding="utf-8"))
    diff_new = sum(1 for k in NEW_PRIVACY_KEYS if zh_cat[k] != zhtw_cat[k])
    assert diff_new >= int(len(NEW_PRIVACY_KEYS) * 0.85), (
        f"zh vs zh-TW differed on only {diff_new}/{len(NEW_PRIVACY_KEYS)}"
    )


def test_node_privacy_settings_static_fallback_and_rtl_rendering() -> None:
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
      const next = force === undefined ? !s.has(c) : Boolean(force);
      if (next) s.add(c);
      else s.delete(c);
      el.className = Array.from(s).join(" ");
      return next;
    },
    contains: (c) => String(el.className || "").split(/\s+/).filter(Boolean).includes(c),
  });
  const makeEl = (tag, props = {}) => {
    let htmlBuf = "";
    const listeners = {};
    const el = {
      tagName: String(tag).toUpperCase(),
      id: props.id || "",
      className: props.className || "",
      hidden: Boolean(props.hidden),
      disabled: Boolean(props.disabled),
      open: false,
      value: "",
      checked: false,
      selected: false,
      dir: props.dir || "",
      textContent: "",
      title: "",
      placeholder: "",
      children: [],
      attrs: {},
      dataset: props.dataset || {},
      style: {},
      scrollTop: 0,
      get innerHTML() { return htmlBuf; },
      set innerHTML(val) {
        htmlBuf = String(val == null ? "" : val);
        for (const m of htmlBuf.matchAll(/\bid="([^"]+)"/g)) {
          if (!byId.has(m[1])) makeEl("div", { id: m[1] });
        }
      },
      setAttribute(k, v) {
        this.attrs[k] = String(v);
        if (k === "id") { this.id = String(v); byId.set(this.id, this); }
        if (k === "lang") this.lang = String(v);
        if (k === "dir") this.dir = String(v);
      },
      getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; },
      appendChild(c) { c.parentNode = this; this.children.push(c); if (c.id) byId.set(c.id, c); return c; },
      removeChild(c) { this.children = this.children.filter((x) => x !== c); },
      remove() { if (this.id) byId.delete(this.id); },
      addEventListener(ev, fn) { (listeners[ev] = listeners[ev] || []).push(fn); },
      dispatchEvent(ev) { for (const fn of (listeners[ev.type] || [])) fn(ev); },
      showModal() { this.open = true; },
      close() { this.open = false; },
      focus() {},
      scrollIntoView() {},
      closest() { return null; },
      querySelectorAll() { return []; },
      querySelector(sel) { return typeof sel === "string" && sel.startsWith("#") ? (byId.get(sel.slice(1)) || null) : null; },
      getBoundingClientRect() { return { left: 0, top: 0, right: 390, bottom: 844 }; },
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
    "globalTrustAlertBanner", "serverReloadBtn", "serverRestartBanner", "readonlyModeBanner",
    "popoutHeaderBar", "popoutRepoName", "popoutTabTitle", "popoutAutoRefreshWrap",
    "popoutAutoRefreshChk", "popoutLiveBadge", "dockBackBtn", "popoutActiveBanner"
  ]) {
    if (!byId.has(id)) body.appendChild(makeEl(id.includes("Dialog") || id === "cmdPalette" ? "dialog" : "div", { id }));
  }

  const store = new Map();
  let fetchCalls = 0;
  const errors = [];
  const win = {
    innerWidth: 390,
    location: { hash: "#overview", search: "", pathname: "/", href: "http://127.0.0.1:8765/" },
    history: { replaceState() {} },
    localStorage: {
      getItem: (k) => (store.has(k) ? store.get(k) : null),
      setItem: (k, v) => store.set(k, String(v)),
      removeItem: (k) => store.delete(k),
    },
    matchMedia: () => ({ matches: false, addEventListener() {} }),
    __EOS_SNAPSHOT__: opts.snapshot || {
      meta: {
        repo_id: "demo-static",
        repo_name: "Demo Static",
        counts: {},
        repo_posture: "private_may_publish",
        privacy_pin_valid: true,
        privacy_banner: "EOS Privacy Posture: private_may_publish (inferred_remote) | Git-tracked: public_tracked only\nPin: pinned | Active exceptions: 0 | Local-private: .eos-local/",
      },
      streams: [], epics: [], items: [], decisions: [], owner_inbox: [],
      dag: { nodes: [], edges: [] }, knowledge: { nodes: [], edges: [] },
      audit: { stale_evidence: [], awaiting_owner: [], overdue_ledger: [], parse_errors: [] },
    },
    __EOS_LIVE_API__: opts.liveApi || null,
    __EOS_RUNTIME__: opts.runtime || {
      live_api: opts.liveApi || null,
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
  const sandbox = {
    window: win,
    document: doc,
    navigator: { languages: ["en-US"], language: "en-US" },
    localStorage: win.localStorage,
    history: win.history,
    HTMLDialogElement: function () {},
    AbortController,
    ResizeObserver: class { observe() {} disconnect() {} },
    URL, Blob, URLSearchParams, Intl, Map, Set, Array, Object, Number, String, Boolean, Math, Date, RegExp, JSON, Promise, Error,
    setTimeout, clearTimeout,
    setInterval: () => 1,
    clearInterval: () => {},
    requestAnimationFrame: () => 1,
    cancelAnimationFrame: () => {},
    fetch: async (...args) => {
      fetchCalls += 1;
      if (opts.fetchImpl) return opts.fetchImpl(...args);
      throw new Error("Unexpected fetch in static mode");
    },
    console: { log: console.log, warn: (...a) => errors.push(a.join(" ")), error: (...a) => errors.push(a.join(" ")) },
    module: { exports: {} },
  };
  sandbox.HTMLDialogElement.prototype = { closedBy: "any" };
  sandbox.globalThis = sandbox;
  vm.runInNewContext(fs.readFileSync("framework/site_assets/app.js", "utf8"), sandbox);
  return { app: sandbox.module.exports, doc, byId, getFetchCalls: () => fetchCalls, errors };
}

(async () => {
  // 1. Static / offline snapshot fallback: zero fetch calls, zero console errors, pinned badge from banner
  const stEnv = createDomSandbox();
  await stEnv.app.openSettingsModal();
  assert.strictEqual(stEnv.getFetchCalls(), 0, "Static mode must not fetch /api/privacy/posture");
  assert.strictEqual(stEnv.errors.length, 0, "Zero console errors in static mode");
  assert.strictEqual(stEnv.byId.get("privacyPostureBadge").textContent, enCatalog["settings.privacy_posture_private_may_publish_label"]);
  assert.strictEqual(stEnv.byId.get("privacyPinBadge").textContent, enCatalog["settings.privacy_pin_verified"]);
  assert.strictEqual(stEnv.byId.get("privacyPolicyBannerText").getAttribute("dir"), "ltr");
  assert.strictEqual(stEnv.byId.get("privacyPostureSelect").disabled, true);
  assert.strictEqual(stEnv.byId.get("privacyPostureSaveBtn").disabled, true);
  assert.strictEqual(stEnv.byId.get("privacyExcSubmitBtn").disabled, true);
  assert.strictEqual(stEnv.byId.get("privacyPostureReadonlyHint").textContent, enCatalog["settings.privacy_readonly_hint"]);

  // 2. Tampered pin in snapshot metadata renders fail-closed danger badge & warning
  const tampEnv = createDomSandbox({
    snapshot: {
      meta: {
        repo_id: "tamp-repo",
        repo_name: "Tampered Repo",
        counts: {},
        repo_posture: "public",
        privacy_pin_valid: false,
        privacy_banner: "EOS Privacy Posture: public (explicit)\nPin: tampered | Active exceptions: 0",
      },
      streams: [], epics: [], items: [], decisions: [], owner_inbox: [],
      dag: { nodes: [], edges: [] }, knowledge: { nodes: [], edges: [] },
      audit: { stale_evidence: [], awaiting_owner: [], overdue_ledger: [], parse_errors: [] },
    },
  });
  await tampEnv.app.openSettingsModal();
  assert.strictEqual(tampEnv.byId.get("privacyPostureBadge").textContent, enCatalog["settings.privacy_posture_public_label"]);
  assert.strictEqual(tampEnv.byId.get("privacyPinBadge").textContent, enCatalog["settings.privacy_pin_tampered"]);
  assert(tampEnv.byId.get("privacyPinWarning"), "Tampered pin must render warning banner");

  // 3. RTL (Arabic & Hebrew) preserves dir="rtl" document while isolating paths/banner/inputs as dir="ltr"
  for (const rtlCode of ["ar", "he"]) {
    await stEnv.app.__EOS_I18N_API__.setLocale(rtlCode);
    assert.strictEqual(stEnv.doc.documentElement.dir, "rtl");
    const cat = bundles[rtlCode];
    assert.strictEqual(stEnv.byId.get("privacyPostureBadge").textContent, cat["settings.privacy_posture_private_may_publish_label"]);
    assert.strictEqual(stEnv.byId.get("privacyPostureSaveBtn").textContent, cat["settings.privacy_posture_save_btn"]);
    assert.strictEqual(stEnv.byId.get("privacyPolicyBannerText").getAttribute("dir"), "ltr");
    assert.strictEqual(stEnv.byId.get("privacyExcRelPathInput").getAttribute("dir"), "ltr");
    assert.strictEqual(stEnv.byId.get("privacyExcRuleCodeInput").getAttribute("dir"), "ltr");
    assert.strictEqual(stEnv.byId.get("privacyExcExpiresInput").getAttribute("dir"), "ltr");
  }

  console.log("NODE_PRIVACY_STATIC_AND_RTL_OK");
})();
'''
    out = _run_node(node_script)
    assert "NODE_PRIVACY_STATIC_AND_RTL_OK" in out


def test_node_privacy_settings_live_writable_backend_roundtrip(tmp_path: Path) -> None:
    repo = _init_git_repo(tmp_path)
    wr_srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic_mod)
    try:
        # Pre-seed a clean snapshot and exercise Node app.js bridged directly to wr_srv via _dispatch_site-like JSON payloads
        snap = cns_site.site_snapshot(repo, exclude_private=False, epic_mod=epic_mod)
        _, initial_posture = _dispatch_site(wr_srv, "GET", "/api/privacy/posture")
        assert initial_posture["ok"] is True

        # Switch posture to private_team via backend
        hdrs = {"X-SwarmCNS-CSRF": wr_srv.cns_csrf_token}
        st_pin, pinned_payload = _dispatch_site(
            wr_srv, "POST", "/api/privacy/posture", body_json={"repo_posture": "private_team"}, headers=hdrs
        )
        assert st_pin == 200 and pinned_payload["repo_posture"] == "private_team"

        # Layer-0 secret file rejected with HTTP 400
        st_l0, l0_payload = _dispatch_site(
            wr_srv,
            "POST",
            "/api/privacy/exception",
            body_json={"rel_path": "specs/EPIC_001_PRV/_cns/work/S1-02.md", "rule_code": "PRIV-02", "reason": "bad"},
            headers=hdrs,
        )
        assert st_l0 == 400 and l0_payload["error"] == "deny_hard_never_commit"

        # Valid exception granted
        st_ok, ok_payload = _dispatch_site(
            wr_srv,
            "POST",
            "/api/privacy/exception",
            body_json={
                "rel_path": "specs/EPIC_001_PRV/_cns/work/S1-01.md",
                "rule_code": "PRIV-02",
                "reason": "Public design summary approved",
                "expires_at": "2027-01-31T00:00:00Z",
            },
            headers=hdrs,
        )
        assert st_ok == 200 and ok_payload["ok"] is True
        exc_id = ok_payload["exception"]["id"]
        _, after_grant = _dispatch_site(wr_srv, "GET", "/api/privacy/posture")

        # Revoke payload from backend
        st_rev, rev_payload = _dispatch_site(
            wr_srv, "POST", "/api/privacy/exception-revoke", body_json={"exception_id": exc_id}, headers=hdrs
        )
        assert st_rev == 200 and rev_payload["revoked"] is True
        _, after_revoke = _dispatch_site(wr_srv, "GET", "/api/privacy/posture")

        # Drive the actual frontend JS handlers against those exact backend responses
        node_script = rf'''
const fs = require("fs");
const vm = require("vm");
const assert = require("assert");

const localesMeta = JSON.parse(fs.readFileSync("framework/site_assets/i18n/locales.json", "utf8"));
const enCatalog = JSON.parse(fs.readFileSync("framework/site_assets/i18n/en.json", "utf8"));
const snap = {json.dumps(snap)};
const initialPosture = {json.dumps(initial_posture)};
const pinnedPayload = {json.dumps(pinned_payload)};
const l0Payload = {json.dumps(l0_payload)};
const okPayload = {json.dumps(ok_payload)};
const afterGrant = {json.dumps(after_grant)};
const revPayload = {json.dumps(rev_payload)};
const afterRevoke = {json.dumps(after_revoke)};
const csrfToken = {json.dumps(wr_srv.cns_csrf_token)};

const byId = new Map();
const makeEl = (tag, props = {{}}) => {{
  let htmlBuf = "";
  const listeners = {{}};
  const el = {{
    tagName: String(tag).toUpperCase(),
    id: props.id || "",
    className: props.className || "",
    hidden: Boolean(props.hidden),
    disabled: Boolean(props.disabled),
    open: false, value: "", checked: false, selected: false, dir: "", textContent: "", title: "", placeholder: "",
    children: [], attrs: {{}}, dataset: props.dataset || {{}}, style: {{}}, scrollTop: 0,
    classList: {{ add(){{}}, remove(){{}}, toggle(){{}}, contains(){{ return false; }} }},
    get innerHTML() {{ return htmlBuf; }},
    set innerHTML(val) {{
      htmlBuf = String(val == null ? "" : val);
      for (const m of htmlBuf.matchAll(/\bid="([^"]+)"/g)) {{
        if (!byId.has(m[1])) makeEl("div", {{ id: m[1] }});
      }}
    }},
    setAttribute(k, v) {{ this.attrs[k] = String(v); if (k === "dir") this.dir = String(v); }},
    getAttribute(k) {{ return k in this.attrs ? this.attrs[k] : null; }},
    appendChild(c) {{ c.parentNode = this; this.children.push(c); if (c.id) byId.set(c.id, c); return c; }},
    removeChild(c) {{ this.children = this.children.filter((x) => x !== c); }},
    remove() {{ if (this.id) byId.delete(this.id); }},
    addEventListener(ev, fn) {{ (listeners[ev] = listeners[ev] || []).push(fn); }},
    dispatchEvent(ev) {{ for (const fn of (listeners[ev.type] || [])) fn(ev); }},
    showModal() {{ this.open = true; }}, close() {{ this.open = false; }}, focus() {{}},
    closest() {{ return null; }}, querySelectorAll() {{ return []; }},
    querySelector(sel) {{
      if (typeof sel === "string" && sel.startsWith("#")) return byId.get(sel.slice(1)) || null;
      if (sel === ".toast-close-btn") return makeEl("button");
      return null;
    }},
    getBoundingClientRect() {{ return {{ left: 0, top: 0, right: 800, bottom: 600 }}; }},
  }};
  Object.assign(el, props);
  if (el.id) byId.set(el.id, el);
  return el;
}};

const root = makeEl("html", {{ lang: "en-US", dir: "ltr" }});
const body = makeEl("body");
root.appendChild(body);
for (const id of [
  "repoTitle", "repoMeta", "count-kanban", "count-epics", "count-graphs", "count-audit", "count-chronology",
  "globalSearch", "globalSearchClear", "globalSearchKbd", "refreshBtn", "autoRefreshWrap", "autoRefreshChk",
  "quickAddBtn", "alertsToggleBtn", "settingsBtn", "chatToggleBtn", "chatCloseBtn", "chatForm", "chatInput",
  "chatFabWrap", "chatFabBtn", "chatFabHideBtn", "inspectorDialog", "inspectorTitle", "inspectorBadges",
  "inspectorBody", "cmdPalette", "cmdPaletteInput", "cmdPaletteList", "cmdPaletteBtn", "exportMenuWrap",
  "exportMenuBtn", "exportDropdown", "toastStack", "topInboxBtn", "topInboxUnreadBadge",
  "portfolioControlsWrap", "portfolioRepoSelect", "portfolioDrawerBtn", "portfolioCountBadge",
  "globalTrustAlertBanner", "serverReloadBtn", "serverRestartBanner", "readonlyModeBanner",
  "panel-overview", "panel-kanban", "panel-epics", "panel-graphs", "panel-audit", "panel-chronology", "panel-board"
]) makeEl(id.includes("Dialog") ? "dialog" : "div", {{ id }});

let currentPrivacyState = initialPosture;
const requests = [];
const sandbox = {{
  window: {{
    innerWidth: 1280,
    location: {{ hash: "#overview", search: "", pathname: "/", href: "http://127.0.0.1:8765/" }},
    history: {{ replaceState() {{}} }},
    localStorage: {{ getItem: () => null, setItem() {{}}, removeItem() {{}} }},
    matchMedia: () => ({{ matches: false, addEventListener() {{}} }}),
    addEventListener() {{}},
    __EOS_SNAPSHOT__: snap,
    __EOS_LIVE_API__: "/api/snapshot.json",
    __EOS_RUNTIME__: {{
      live_api: "/api/snapshot.json",
      writable: true,
      csrf_token: csrfToken,
      settings_api: "/api/settings",
    }},
    __EOS_I18N_META__: localesMeta,
    __EOS_I18N_EN__: enCatalog,
  }},
  document: {{
    body, documentElement: root, title: "", hidden: false, activeElement: body,
    getElementById: (id) => byId.get(id) || null,
    createElement: (tag) => makeEl(tag),
    querySelector: () => null, querySelectorAll: () => [], addEventListener() {{}},
  }},
  navigator: {{ languages: ["en-US"] }},
  HTMLDialogElement: function() {{}},
  AbortController, ResizeObserver: class {{ observe(){{}} disconnect(){{}} }},
  URL, Blob, URLSearchParams, Intl, Map, Set, Array, Object, Number, String, Boolean, Math, Date, RegExp, JSON, Promise, Error,
  setTimeout, clearTimeout, setInterval: () => 1, clearInterval: () => {{}}, requestAnimationFrame: () => 1, cancelAnimationFrame: () => {{}},
  console,
  fetch: async (url, init = {{}}) => {{
    const method = (init && init.method) || "GET";
    const hdrs = (init && init.headers) || {{}};
    const bodyObj = init && init.body ? JSON.parse(init.body) : null;
    requests.push({{ method, url, hdrs, bodyObj }});
    if (url === "/api/settings") {{
      return {{ ok: true, status: 200, headers: {{ get: () => null }}, json: async () => ({{ provider: "local", model: "eos-local", providers: [{{ id: "local", label: "Local", requires_key: false }}] }}) }};
    }}
    if (url === "/api/privacy/posture" && method === "GET") {{
      return {{ ok: true, status: 200, headers: {{ get: () => null }}, json: async () => currentPrivacyState }};
    }}
    if (url === "/api/privacy/posture" && method === "POST") {{
      assert.strictEqual(hdrs["X-SwarmCNS-CSRF"], csrfToken);
      assert.strictEqual(bodyObj.repo_posture, "private_team");
      currentPrivacyState = pinnedPayload;
      return {{ ok: true, status: 200, headers: {{ get: () => null }}, json: async () => pinnedPayload }};
    }}
    if (url === "/api/privacy/exception" && method === "POST") {{
      assert.strictEqual(hdrs["X-SwarmCNS-CSRF"], csrfToken);
      if (bodyObj.rel_path.includes("S1-02.md")) {{
        return {{ ok: false, status: 400, headers: {{ get: () => null }}, json: async () => l0Payload }};
      }}
      currentPrivacyState = afterGrant;
      return {{ ok: true, status: 200, headers: {{ get: () => null }}, json: async () => okPayload }};
    }}
    if (url === "/api/privacy/exception-revoke" && method === "POST") {{
      assert.strictEqual(hdrs["X-SwarmCNS-CSRF"], csrfToken);
      currentPrivacyState = afterRevoke;
      return {{ ok: true, status: 200, headers: {{ get: () => null }}, json: async () => revPayload }};
    }}
    throw new Error("Unexpected fetch: " + method + " " + url);
  }},
  module: {{ exports: {{}} }},
}};
sandbox.HTMLDialogElement.prototype = {{ closedBy: "any" }};
sandbox.globalThis = sandbox;
vm.runInNewContext(fs.readFileSync("framework/site_assets/app.js", "utf8"), sandbox);
const app = sandbox.module.exports;

(async () => {{
  await app.openSettingsModal();
  assert.strictEqual(byId.get("privacyPostureSelect").disabled, false);
  assert.strictEqual(byId.get("privacyPostureSaveBtn").disabled, false);
  assert.strictEqual(byId.get("privacyExcSubmitBtn").disabled, false);

  // Switch posture via savePrivacyPosture
  await app.savePrivacyPosture("private_team", byId.get("privacyPostureStatus"), byId.get("privacyPostureSaveBtn"));
  assert.strictEqual(byId.get("privacyPostureBadge").textContent, enCatalog["settings.privacy_posture_private_team_label"]);
  assert.strictEqual(byId.get("privacyPinBadge").textContent, enCatalog["settings.privacy_pin_verified"]);

  // Attempt Layer-0 secret exemption -> localized Layer-0 denial message rendered
  const errRes = await app.addPrivacyException(
    {{ rel_path: "specs/EPIC_001_PRV/_cns/work/S1-02.md", rule_code: "PRIV-02", reason: "bad" }},
    byId.get("privacyExcStatus"),
    byId.get("privacyExcSubmitBtn")
  );
  assert.strictEqual(errRes, null);
  assert.strictEqual(byId.get("privacyExcStatus").hidden, false);
  assert(byId.get("privacyExcStatus").className.includes("is-error"));
  assert.strictEqual(byId.get("privacyExcStatus").children[0].textContent, enCatalog["settings.privacy_exc_layer0_denied"]);

  // Valid exception -> list updates with dir="ltr" rel_path and sha256 prefix + Revoke button
  const okRes = await app.addPrivacyException(
    {{ rel_path: "specs/EPIC_001_PRV/_cns/work/S1-01.md", rule_code: "PRIV-02", reason: "Public design summary approved", expires_at: "2027-01-31T00:00:00Z" }},
    byId.get("privacyExcStatus"),
    byId.get("privacyExcSubmitBtn")
  );
  assert(okRes && okRes.ok === true);
  assert.strictEqual(byId.get("privacyExceptionsList").children.length, 1);
  const excRow = byId.get("privacyExceptionsList").children[0];
  const metaChildren = excRow.children[0].children[0].children;
  assert.strictEqual(metaChildren[0].textContent, "specs/EPIC_001_PRV/_cns/work/S1-01.md");
  assert.strictEqual(metaChildren[0].getAttribute("dir"), "ltr");
  assert.strictEqual(metaChildren[2].getAttribute("dir"), "ltr");
  assert(metaChildren[2].textContent.startsWith("sha256:"));

  // Revoke exception -> list returns to empty state
  await app.revokePrivacyException({json.dumps(exc_id)}, excRow.children[1].children[0]);
  assert.strictEqual(byId.get("privacyExceptionsList").children[0].textContent, enCatalog["settings.privacy_exceptions_empty"]);

  assert(requests.some((r) => r.method === "POST" && r.url === "/api/privacy/posture"));
  assert(requests.some((r) => r.method === "POST" && r.url === "/api/privacy/exception"));
  assert(requests.some((r) => r.method === "POST" && r.url === "/api/privacy/exception-revoke"));
  console.log("NODE_PRIVACY_WRITABLE_BACKEND_ROUNDTRIP_OK");
}})();
'''
        out = _run_node(node_script)
        assert "NODE_PRIVACY_WRITABLE_BACKEND_ROUNDTRIP_OK" in out
    finally:
        wr_srv.server_close()
