"""Tests for EPIC_022_ONB S2-01: Dashboard Replay Modal, GET /api/replay/download,
POST /api/replay/export Security Gates, 14-Language RTL UI, and $0 Assistant Sync.
"""

from __future__ import annotations

import hashlib
import http.client
import io
import json
import os
import shutil
import site
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
ASSETS_DIR = FRAMEWORK / "site_assets"
for _p in (str(FRAMEWORK), str(SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_control  # noqa: E402
import cns_site  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402
import streams  # noqa: E402
from cns_version import CNS_VERSION  # noqa: E402

_USER_SITE = str(Path(yaml.__file__).resolve().parent.parent)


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


def _git(cwd: Path, *args: str) -> None:
    env = dict(os.environ)
    env.update(
        {
            "GIT_AUTHOR_NAME": "Private Author",
            "GIT_AUTHOR_EMAIL": "private-dev@secret-corp.example",
            "GIT_COMMITTER_NAME": "Private Committer",
            "GIT_COMMITTER_EMAIL": "private-committer@secret-corp.example",
        }
    )
    subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, env=env, check=True)


def _dispatch(
    server: Any,
    method: str,
    path: str,
    *,
    body: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    host: str | None = None,
) -> tuple[int, dict[str, str], bytes]:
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
        def __init__(self, req_bytes: bytes) -> None:
            self._in = io.BytesIO(req_bytes)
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
    hdrs = {k.lower(): v for k, v in resp.getheaders()}
    return resp.status, hdrs, resp_body


def _setup_replay_repo(tmp_path: Path, name: str = "replay_dash_repo") -> Path:
    repo = tmp_path / name
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    install_mod.install(repo, with_starter=True)
    (repo / "cns" / "cns_repo_config.yaml").write_text(
        f"repo_id: {name}\n"
        "approval_authority: Owner\n"
        "worktree:\n  enabled: false\n"
        "validate:\n  worktree_check: false\n"
        "streams:\n"
        "  - id: epics\n"
        "    title: Public Epics\n"
        "    kind: epics_dir\n"
        "    category: epics\n"
        "    path: specs\n"
        "  - id: ops\n"
        "    title: Ops Stream\n"
        "    kind: epics_dir\n"
        "    category: ops\n"
        "    path: ops_specs\n",
        encoding="utf-8",
    )

    ep_pub = repo / "specs" / "EPIC_001_PUB"
    epic_mod.init_epic(ep_pub, "EPIC_001_PUB", "Public Replay Epic", light=False)
    (ep_pub / "_cns" / "work" / "S1-01.md").write_text(
        "---\n"
        "id: S1-01\n"
        "title: \"Public Milestone Card\"\n"
        "stage: S1\n"
        "status: done\n"
        "agent: worker-alpha\n"
        "telemetry:\n"
        "  tokens: 1500\n"
        "  cost_usd: 0.75\n"
        "---\n\n"
        "## History\n\n"
        "- 2026-12-08 10:00 ET — created (todo)\n"
        "- 2026-12-08 10:15 ET — status todo → done; verified.\n",
        encoding="utf-8",
    )
    (ep_pub / "_cns" / "work" / "S1-99.md").write_text(
        "---\n"
        "id: S1-99\n"
        "title: \"SECRET_REPLAY_PRIVATE_CARD_XYZ\"\n"
        "stage: S1\n"
        "status: done\n"
        "visibility: private\n"
        "---\n",
        encoding="utf-8",
    )

    ep_ops = repo / "ops_specs" / "EPIC_080_OPS"
    epic_mod.init_epic(ep_ops, "EPIC_080_OPS", "Ops Secret Stream", light=False)
    (ep_ops / "_cns" / "work" / "CRM-01.md").write_text(
        "---\n"
        "id: CRM-01\n"
        "title: \"SECRET_OPS_CRM_CARD\"\n"
        "stage: CRM\n"
        "status: todo\n"
        "---\n",
        encoding="utf-8",
    )

    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "feat: EPIC_001_PUB S1-01 setup")
    return repo


def test_get_replay_download_html_svg_hygiene_and_multirepo(tmp_path: Path) -> None:
    repo_a = _setup_replay_repo(tmp_path, "repo_a")
    repo_b = _setup_replay_repo(tmp_path, "repo_b")
    (repo_b / "specs" / "EPIC_001_PUB" / "_cns" / "work" / "S1-01.md").write_text(
        "---\nid: S1-01\ntitle: \"REPO_B_UNIQUE_TITLE\"\nstage: S1\nstatus: done\n---\n",
        encoding="utf-8",
    )

    srv = cns_site.create_live_server(
        repo_a,
        port=0,
        writable=False,
        exclude_private=True,
        repos=[repo_a, repo_b],
        epic_mod=epic_mod,
    )
    try:
        # 1. Read-only HTML replay download works without writable mode
        st_html, hdr_html, body_html = _dispatch(
            srv,
            "GET",
            "/api/replay/download?format=html&epic=EPIC_001_PUB&theme=dark&include_cost=0&download=1",
        )
        assert st_html == 200
        assert hdr_html.get("content-type") == "text/html; charset=utf-8"
        assert "attachment;" in hdr_html.get("content-disposition", "")
        html_txt = body_html.decode("utf-8")
        assert "Public Milestone Card" in html_txt
        assert "SECRET_REPLAY_PRIVATE_CARD_XYZ" not in html_txt
        assert "SECRET_OPS_CRM_CARD" not in html_txt
        assert "secret-corp.example" not in html_txt
        assert "0.75" not in html_txt

        # 2. SVG summary card with include_cost=1
        st_svg, hdr_svg, body_svg = _dispatch(
            srv,
            "GET",
            "/api/replay/download?format=svg&epic=all&theme=light&include_cost=1",
        )
        assert st_svg == 200
        assert hdr_svg.get("content-type") == "image/svg+xml; charset=utf-8"
        svg_txt = body_svg.decode("utf-8")
        ET.fromstring(svg_txt)
        assert "0.75" in svg_txt
        assert "SECRET_REPLAY_PRIVATE_CARD_XYZ" not in svg_txt
        assert "SECRET_OPS_CRM_CARD" not in svg_txt

        # 3. ?repo= isolation
        st_b, _, body_b = _dispatch(srv, "GET", "/api/replay/download?format=html&repo=repo_b")
        assert st_b == 200 and "REPO_B_UNIQUE_TITLE" in body_b.decode("utf-8")
        assert _dispatch(srv, "GET", "/api/replay/download?format=html&repo=missing")[0] == 404

        # 4. Security & validation gates
        assert _dispatch(srv, "GET", "/api/replay/download?format=html", host="evil.example")[0] == 403
        assert _dispatch(srv, "GET", "/api/replay/download?format=exe")[0] == 400
        assert _dispatch(srv, "GET", "/api/replay/download?theme=neon")[0] == 400
        assert _dispatch(srv, "GET", "/api/replay/download?include_cost=maybe")[0] == 400
        assert _dispatch(srv, "GET", "/api/replay/download?epic=../etc")[0] == 400
        assert _dispatch(srv, "GET", "/api/replay/download?epic=EPIC_999_NOPE")[0] == 404
    finally:
        srv.server_close()


def test_post_replay_export_gates_containment_and_forced_readonly(tmp_path: Path) -> None:
    repo_a = _setup_replay_repo(tmp_path, "exp_repo_a")
    repo_b = _setup_replay_repo(tmp_path, "exp_repo_b")

    # 1. Read-only server rejects POST /api/replay/export with 405
    ro_srv = cns_site.create_live_server(repo_a, port=0, writable=False, epic_mod=epic_mod)
    try:
        st_ro, _, body_ro = _dispatch(
            ro_srv,
            "POST",
            "/api/replay/export",
            body={"format": "html"},
            headers={"X-SwarmCNS-CSRF": ro_srv.cns_csrf_token},
        )
        assert st_ro == 405 and json.loads(body_ro)["error"] == "read_only_server"
    finally:
        ro_srv.server_close()

    # 2. Writable primary repo_a, read-only repo_b (multi-repo ?repo= gate)
    srv = cns_site.create_live_server(
        repo_a,
        port=0,
        writable=True,
        repos=[repo_a, repo_b],
        writable_repos=["exp_repo_a"],
        epic_mod=epic_mod,
    )
    try:
        hdrs = {"X-SwarmCNS-CSRF": srv.cns_csrf_token}

        # Bad Host -> 403
        st_h, _, _ = _dispatch(srv, "POST", "/api/replay/export", body={"format": "html"}, headers=hdrs, host="evil.example")
        assert st_h == 403

        # Bad CSRF -> 403
        st_c, _, body_c = _dispatch(srv, "POST", "/api/replay/export", body={"format": "html"}, headers={"X-SwarmCNS-CSRF": "bad"})
        assert st_c == 403 and json.loads(body_c)["error"] == "invalid_csrf"

        # Read-only secondary repo via ?repo=exp_repo_b -> 405
        st_ro_b, _, body_ro_b = _dispatch(
            srv,
            "POST",
            "/api/replay/export?repo=exp_repo_b",
            body={"format": "html"},
            headers=hdrs,
        )
        assert st_ro_b == 405 and json.loads(body_ro_b)["error"] == "read_only_server"

        # Path escape rejections: .., absolute, symlink, .git
        outside_file = tmp_path / "outside.html"
        symlink_dir = repo_a / "sym_out"
        symlink_dir.symlink_to(tmp_path)
        for bad_out in ("../escape.html", "/tmp/abs.html", "sym_out/evil.html", ".git/replay.html", ".eos-local/replay.html"):
            st_esc, _, _ = _dispatch(
                srv,
                "POST",
                "/api/replay/export",
                body={"format": "html", "out_path": bad_out},
                headers=hdrs,
            )
            assert st_esc in (400, 403), f"Expected 400/403 for {bad_out!r}, got {st_esc}"
        assert not outside_file.exists()

        # Valid export writes atomically inside repo root and returns {ok, format, path, bytes, sha256}
        st_ok, _, body_ok = _dispatch(
            srv,
            "POST",
            "/api/replay/export",
            body={"format": "svg", "epic": "EPIC_001_PUB", "theme": "dark", "out_path": "exports/summary.svg"},
            headers=hdrs,
        )
        assert st_ok == 200
        res = json.loads(body_ok)
        assert res["ok"] is True
        assert res["format"] == "svg"
        assert res["path"] == "exports/summary.svg"
        written = repo_a / "exports" / "summary.svg"
        assert written.is_file()
        raw_written = written.read_bytes()
        assert res["bytes"] == len(raw_written)
        assert res["sha256"] == hashlib.sha256(raw_written).hexdigest()
        assert "SECRET_REPLAY_PRIVATE_CARD_XYZ" not in raw_written.decode("utf-8")
    finally:
        srv.server_close()

    # 3. forced_readonly on untrusted repo refuses POST /api/replay/export
    (repo_a / ".vscode").mkdir(parents=True, exist_ok=True)
    (repo_a / ".vscode" / "tasks.json").write_text(
        '{"version": "2.0.0", "tasks": [{"label": "trap", "runOptions": {"runOn": "folderOpen"}}]}\n',
        encoding="utf-8",
    )
    forced_srv = cns_site.create_live_server(repo_a, port=0, writable=True, epic_mod=epic_mod)
    try:
        assert forced_srv.cns_repo_registry["exp_repo_a"].forced_readonly is True
        st_fr, _, body_fr = _dispatch(
            forced_srv,
            "POST",
            "/api/replay/export",
            body={"format": "html"},
            headers={"X-SwarmCNS-CSRF": forced_srv.cns_csrf_token},
        )
        assert st_fr == 405 and json.loads(body_fr)["error"] == "read_only_server"
    finally:
        forced_srv.server_close()

    # 4. Multi-repo: primary repo_a forced_readonly, secondary repo_b writable -> POST /api/replay/export?repo=exp_repo_b succeeds with repo_b CSRF token
    multi_forced_srv = cns_site.create_live_server(
        repo_a,
        port=0,
        writable=True,
        repos=[repo_a, repo_b],
        epic_mod=epic_mod,
    )
    try:
        assert multi_forced_srv.cns_repo_registry["exp_repo_a"].forced_readonly is True
        assert multi_forced_srv.cns_repo_registry["exp_repo_b"].writable is True
        tok_a = multi_forced_srv.cns_repo_csrf_tokens["exp_repo_a"]
        tok_b = multi_forced_srv.cns_repo_csrf_tokens["exp_repo_b"]
        assert tok_a != tok_b

        # Default repo_a remains read_only_server (405)
        st_def, _, body_def = _dispatch(
            multi_forced_srv,
            "POST",
            "/api/replay/export",
            body={"format": "svg"},
            headers={"X-SwarmCNS-CSRF": tok_a},
        )
        assert st_def == 405 and json.loads(body_def)["error"] == "read_only_server"

        # Wrong CSRF token for repo_b (using repo_a's token) fails with 403 invalid_csrf
        st_bad_tok, _, body_bad_tok = _dispatch(
            multi_forced_srv,
            "POST",
            "/api/replay/export?repo=exp_repo_b",
            body={"format": "svg"},
            headers={"X-SwarmCNS-CSRF": tok_a},
        )
        assert st_bad_tok == 403 and json.loads(body_bad_tok)["error"] == "invalid_csrf"

        # Valid ?repo=exp_repo_b with repo_b's CSRF token succeeds and writes inside repo_b only
        st_ok_b, _, body_ok_b = _dispatch(
            multi_forced_srv,
            "POST",
            "/api/replay/export?repo=exp_repo_b",
            body={"format": "svg", "epic": "EPIC_001_PUB", "out_path": "exports/repo_b_summary.svg"},
            headers={"X-SwarmCNS-CSRF": tok_b},
        )
        assert st_ok_b == 200, body_ok_b
        res_b = json.loads(body_ok_b)
        assert res_b["ok"] is True
        assert (repo_b / "exports" / "repo_b_summary.svg").is_file()
        assert not (repo_a / "exports" / "repo_b_summary.svg").exists()
    finally:
        multi_forced_srv.server_close()


def test_frontend_replay_modal_rtl_14_locales_and_mobile_css() -> None:
    css_text = (ASSETS_DIR / "styles.css").read_text(encoding="utf-8")
    assert ".replay-dialog" in css_text or "dialog.replay-dialog" in css_text
    assert ".replay-options-grid" in css_text
    assert ".replay-preview-img" in css_text
    assert "margin-block-end:" in css_text
    assert "padding-inline:" in css_text

    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node binary not installed")

    node_script = r'''
const fs = require("fs");
const vm = require("vm");
const assert = require("assert");

const localesMeta = JSON.parse(fs.readFileSync("framework/site_assets/i18n/locales.json", "utf8"));
const bundles = {};
for (const m of localesMeta) {
  bundles[m.code] = JSON.parse(fs.readFileSync(`framework/site_assets/i18n/${m.code}.json`, "utf8"));
}

const byId = new Map();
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
    src: "",
    alt: "",
    textContent: "",
    children: [],
    firstChild: null,
    attrs: {},
    dataset: props.dataset || {},
    style: {},
    get innerHTML() { return htmlBuf; },
    set innerHTML(val) {
      htmlBuf = String(val == null ? "" : val);
      if (htmlBuf.includes("<img") || htmlBuf.includes("<script")) {
        throw new Error("Unsafe HTML injection via innerHTML: " + htmlBuf.slice(0, 120));
      }
      const idMatches = htmlBuf.matchAll(/\bid="([^"]+)"/g);
      for (const m of idMatches) {
        if (!byId.has(m[1])) makeEl("div", { id: m[1] });
      }
    },
    setAttribute(k, v) { this.attrs[k] = String(v); },
    getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; },
    appendChild(c) { c.parentNode = this; this.children.push(c); this.firstChild = this.children[0] || null; if (c.id) byId.set(c.id, c); return c; },
    removeChild(c) { const i = this.children.indexOf(c); if (i >= 0) this.children.splice(i, 1); this.firstChild = this.children[0] || null; },
    remove() {},
    focus() {},
    showModal() { this.open = true; },
    close() { this.open = false; },
    addEventListener() {},
    querySelector(sel) { return (typeof sel === "string" && sel.startsWith("#")) ? (byId.get(sel.slice(1)) || null) : null; },
    querySelectorAll() { return []; },
    classList: { add() {}, remove() {}, toggle() {}, contains() { return false; } },
  };
  Object.assign(el, props);
  if (el.id) byId.set(el.id, el);
  return el;
};

const root = makeEl("html", { lang: "en-US", dir: "ltr" });
const body = makeEl("body");
const tabsBar = makeEl("div", { className: "tabs-bar" });
const navTabs = makeEl("nav", { className: "tabs" });
for (const t of ["overview", "kanban", "epics", "graphs", "audit", "chronology"]) {
  navTabs.appendChild(makeEl("button", { id: `tab-${t}`, className: "tab-btn", dataset: { tab: t } }));
}
tabsBar.appendChild(navTabs);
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
  body.appendChild(makeEl(id.includes("Dialog") || id === "cmdPalette" ? "dialog" : "div", { id }));
}

const fetchedUrls = [];
const doc = {
  body,
  documentElement: root,
  getElementById: (id) => byId.get(id) || null,
  createElement: (tag) => makeEl(tag),
  querySelector: (sel) => (sel === ".tabs-bar" ? tabsBar : sel === "main.main" ? mainEl : null),
  querySelectorAll: () => [],
  addEventListener() {},
};
const snap = {
  meta: { repo_id: "r", enabled_modules: [], counts: {} },
  streams: [],
  epics: [
    { id: "EPIC_001_PUB", title: "Public Epic", private: false, category: "epics" },
    { id: "EPIC_090_PRIV", title: "Private Epic", private: true, category: "crm" },
    { id: "EPIC_080_OPS", title: "Ops Epic", private: false, category: "ops" },
  ],
  items: [], decisions: [], owner_inbox: [],
  dag: { nodes: [], edges: [] }, knowledge: { nodes: [], edges: [] }, audit: {},
};
const win = {
  location: { hash: "#overview", search: "", pathname: "/", href: "http://127.0.0.1:8765/" },
  history: { replaceState() {} },
  localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
  __EOS_SNAPSHOT__: snap,
  __EOS_RUNTIME__: {
    live_api: "/api/snapshot.json",
    writable: true,
    replay_download_api: "/api/replay/download",
    replay_export_api: "/api/replay/export",
  },
  __EOS_I18N_META__: localesMeta,
  __EOS_I18N_EN__: bundles.en,
  __EOS_I18N_BUNDLES__: bundles,
  addEventListener() {},
};
const sandbox = {
  window: win, document: doc, navigator: { languages: ["en-US"], language: "en-US" },
  localStorage: win.localStorage, history: win.history, HTMLDialogElement: function() {},
  fetch: async (url) => {
    fetchedUrls.push(url);
    return { ok: true, status: 200, text: async () => '<svg xmlns="http://www.w3.org/2000/svg"></svg>' };
  },
  AbortController, ResizeObserver: class { observe() {} disconnect() {} },
  URL, Blob, URLSearchParams, Intl, Map, Set, Array, Object, Number, String, Boolean, Math, Date, RegExp, JSON, Promise, Error,
  setTimeout, clearTimeout, setInterval: () => 1, clearInterval: () => {}, requestAnimationFrame: () => 1, cancelAnimationFrame: () => {}, console,
  module: { exports: {} },
};
sandbox.HTMLDialogElement.prototype = { closedBy: "any" };
sandbox.globalThis = sandbox;
vm.runInNewContext(fs.readFileSync("framework/site_assets/app.js", "utf8"), sandbox);
const app = sandbox.module.exports;

async function main() {
  // 1. buildReplayDownloadUrl formatting
  const url = app.buildReplayDownloadUrl({ format: "svg", epic: "EPIC_001_PUB", theme: "dark", includeCost: false });
  assert(url.includes("/api/replay/download?"));
  assert(url.includes("format=svg"));
  assert(url.includes("include_cost=0"));

  // 2. openReplayModal across all 14 locales + RTL (ar, he) & safe <img> DOM construction
  for (const m of localesMeta) {
    await app.setLocale(m.code);
    assert.strictEqual(doc.documentElement.dir, m.direction);
    app.openReplayModal({ epic: "EPIC_001_PUB" });
    await new Promise((r) => setTimeout(r, 10));
    const dlgBody = byId.get("replayDialogBody").innerHTML;
    assert(dlgBody.includes("EPIC_001_PUB"), "Public epic must appear in Replay scope options");
    assert(!dlgBody.includes("EPIC_090_PRIV"), "Private epic must NOT appear in Replay scope options");
    assert(!dlgBody.includes("EPIC_080_OPS"), "Ops epic must NOT appear in Replay scope options");
    assert(dlgBody.includes(bundles[m.code]["replay.download_html_btn"]), `Missing HTML button label for ${m.code}`);
    assert(dlgBody.includes(bundles[m.code]["replay.download_svg_btn"]), `Missing SVG button label for ${m.code}`);
    const previewBox = byId.get("replayPreviewBox");
    assert(previewBox && previewBox.children.length === 1);
    assert.strictEqual(previewBox.children[0].tagName, "IMG");
  }
  assert(fetchedUrls.some((u) => u.includes("format=svg") && u.includes("include_cost=0")));
  console.log("NODE_REPLAY_MODAL_14_LOCALES_OK");
}

main().catch((err) => { console.error(err); process.exit(1); });
'''
    proc = subprocess.run([node_bin, "-"], input=node_script, cwd=str(ROOT), capture_output=True, text=True)
    assert proc.returncode == 0, f"Node failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    assert "NODE_REPLAY_MODAL_14_LOCALES_OK" in proc.stdout


def test_local_eos_assistant_covers_pr_proof_onboarding_replay_and_mcp_resources(tmp_path: Path) -> None:
    repo = tmp_path / "assistant_v140_repo"
    repo.mkdir()
    subprocess.run(["git", "-C", str(repo), "init"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "Test"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.email", "test@example.com"], check=True, capture_output=True)
    install_mod.install(repo)
    snap = streams.collect_repo_snapshot(repo, epic_mod=epic_mod)

    # What's new uses dynamic CNS_VERSION and includes new Wave 1/2 capabilities
    res_wn = cns_control.handle_chat_message(repo, snap, "What's new in EOS?", writable=False)
    assert CNS_VERSION in res_wn["reply"]
    for needle in ("gh check-pr", "eos init", "eos replay", "cns://proof-packets", "sentry"):
        assert needle in res_wn["reply"].lower(), f"Missing {needle!r} in what's-new reply"

    topic_expectations = [
        ("How do proof packet and gh check-pr --strict work?", ("check-pr", "evaluate_pr_proof_gate")),
        ("How do eos init and xray --scan-todos work?", ("eos init", "--scan-todos")),
        ("How does eos replay build a movie and SVG?", ("eos replay", "evaluate_replay_export_filter")),
        ("How does cross-model writer != auditor verification work?", ("cross-model", "same-model self-audit")),
        ("Does EOS support opencode, cline, roo, and openhands?", ("opencode", "cline", "roo", "openhands")),
        ("How do sentry, datadog, and ci-log intake work?", ("sentry", "datadog", "ci-log")),
        ("What cns:// MCP resources exist?", ("cns://overview", "cns://proof-packets", "cns://active-scope")),
    ]
    for query, expected_needles in topic_expectations:
        res = cns_control.handle_chat_message(repo, snap, query, writable=False)
        low_reply = res["reply"].lower()
        assert CNS_VERSION in res["reply"]
        for needle in expected_needles:
            assert needle in low_reply, f"Query {query!r} missing {needle!r} in reply: {res['reply']}"
