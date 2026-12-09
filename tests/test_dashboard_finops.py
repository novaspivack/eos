"""Tests for EPIC_023_TOP S2-01: Dashboard FinOps Leaderboard API & Tab,
Static/Public Export Exclusion, $0 Chat Assistant Intents, and 14-Language RTL UI.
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

import eos_board  # noqa: E402
import eos_config  # noqa: E402
import eos_control  # noqa: E402
import eos_device  # noqa: E402
import eos_site  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402
import streams  # noqa: E402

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
    monkeypatch.setenv("EOS_GLOBAL_HOME", str(fake_home / ".eos"))
    monkeypatch.delenv("EOS_TRUSTED_RUNTIME", raising=False)
    monkeypatch.delenv("EOS_AGENT_ID", raising=False)
    monkeypatch.setattr(eos_config, "_CONFIG", None)
    eos_board.clear_caches()
    epic_mod.clear_path_caches()
    streams.clear_caches()
    return fake_home


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True)


def _dispatch(
    server: Any,
    method: str,
    path: str,
    *,
    headers: dict[str, str] | None = None,
    host: str | None = None,
) -> tuple[int, Any]:
    port = server.server_address[1]
    req_hdrs = {"Host": host if host is not None else f"127.0.0.1:{port}"}
    if headers:
        req_hdrs.update(headers)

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
    req_bytes = ("\r\n".join(req_lines) + "\r\n").encode("utf-8")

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
    return resp.status, resp_body.decode("utf-8", errors="replace")


def _setup_finops_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "finops_dash_repo"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Tester")
    _git(repo, "config", "user.email", "tester@example.com")
    install_mod.install(repo, modules=[], with_starter=False)

    (repo / "eos" / "eos_repo_config.yaml").write_text(
        "repo_id: finops-dash-repo\n"
        "approval_authority: Owner\n"
        "worktree:\n  enabled: false\n"
        "validate:\n  worktree_check: false\n"
        "streams:\n"
        "  - id: epics\n"
        "    title: Epics\n"
        "    kind: epics_dir\n"
        "    category: epics\n"
        "    path: specs\n",
        encoding="utf-8",
    )

    ep_dir = repo / "specs" / "EPIC_001_FIN"
    epic_mod.init_epic(ep_dir, "EPIC_001_FIN", "FinOps Epic", light=False)
    (ep_dir / "evidence").mkdir(parents=True, exist_ok=True)
    log_path = ep_dir / "evidence" / "verify-S1-01.log"
    log_path.write_text("Status: PASS\nExit Code: 0\n", encoding="utf-8")
    digest = hashlib.sha256(log_path.read_bytes()).hexdigest()

    (ep_dir / "_eos" / "work" / "S1-01.md").write_text(
        "---\n"
        "id: S1-01\n"
        "title: \"Verified FinOps Card\"\n"
        "stage: S1\n"
        "status: done\n"
        "agent: worker-claude\n"
        "evidence:\n"
        "  - evidence/verify-S1-01.log\n"
        "evidence_hashes:\n"
        f"  evidence/verify-S1-01.log: sha256:{digest}\n"
        "---\n",
        encoding="utf-8",
    )

    # Private card S1-99 in private stream
    priv_ep = repo / ".eos-local" / "streams" / "secret_ops" / "EPIC_099_PRV"
    epic_mod.init_epic(priv_ep, "EPIC_099_PRV", "Secret Ops Stream", light=False)
    priv_log = priv_ep / "evidence" / "verify-PRV-01.log"
    priv_log.parent.mkdir(parents=True, exist_ok=True)
    priv_log.write_text("Status: PASS\nExit Code: 0\n", encoding="utf-8")
    priv_dig = hashlib.sha256(priv_log.read_bytes()).hexdigest()
    (priv_ep / "_eos" / "work" / "PRV-01.md").write_text(
        "---\n"
        "id: PRV-01\n"
        "title: \"TOP_SECRET_FINOPS_CARD\"\n"
        "stage: PRV\n"
        "status: done\n"
        "visibility: private\n"
        "evidence:\n"
        "  - evidence/verify-PRV-01.log\n"
        "evidence_hashes:\n"
        f"  evidence/verify-PRV-01.log: sha256:{priv_dig}\n"
        "---\n",
        encoding="utf-8",
    )
    local_cfg = repo / ".eos-local" / "eos_local_streams.yaml"
    local_cfg.parent.mkdir(parents=True, exist_ok=True)
    local_cfg.write_text(
        "streams:\n"
        "  - id: secret_ops\n"
        "    title: Secret Ops\n"
        "    kind: epic_stream\n"
        "    category: secret_ops\n"
        "    path: .eos-local/streams/secret_ops/EPIC_099_PRV\n"
        "    private: true\n",
        encoding="utf-8",
    )

    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "init finops repo")

    # Record empirical usage events: 1 verified + 1 rework on public S1-01, 1 private on PRV-01
    eos_device.record_usage_event(
        repo,
        kind="usage",
        card_uid="EPIC_001_FIN/S1-01",
        tokens=15000,
        cost_usd=0.25,
        actor="worker-claude",
        tool="claude",
        model="claude-sonnet-4-5",
        model_family="anthropic",
        wall_seconds=45.0,
        cost_source="explicit",
        stage="S1",
        session_id="sess-pub-1",
        claim_epoch=1,
        attempt_outcome="rework_rewind",
    )
    eos_device.record_usage_event(
        repo,
        kind="usage",
        card_uid="EPIC_001_FIN/S1-01",
        tokens=22000,
        cost_usd=0.40,
        actor="worker-claude",
        tool="claude",
        model="claude-sonnet-4-5",
        model_family="anthropic",
        wall_seconds=65.0,
        cost_source="explicit",
        stage="S1",
        session_id="sess-pub-2",
        claim_epoch=2,
        attempt_outcome="verified_done",
    )
    eos_device.record_usage_event(
        repo,
        kind="usage",
        card_uid="EPIC_099_PRV/PRV-01",
        tokens=99000,
        cost_usd=9.99,
        actor="priv-worker",
        tool="codex",
        model="secret-private-model",
        model_family="openai",
        wall_seconds=120.0,
        cost_source="explicit",
        stage="PRV",
        session_id="sess-priv-1",
        claim_epoch=1,
        attempt_outcome="verified_done",
    )
    return repo


def test_finops_leaderboard_api_privacy_share_card_and_static_exclusion(tmp_path: Path) -> None:
    repo = _setup_finops_repo(tmp_path)

    # Secondary repo for ?repo= routing test
    repo2 = tmp_path / "empty_finops_repo"
    repo2.mkdir()
    _git(repo2, "init", "-b", "main")
    _git(repo2, "config", "user.name", "Tester")
    _git(repo2, "config", "user.email", "tester@example.com")
    install_mod.install(repo2, modules=[], with_starter=False)
    (repo2 / "eos" / "eos_repo_config.yaml").write_text(
        "repo_id: empty-finops\napproval_authority: Owner\nworktree:\n  enabled: false\nvalidate:\n  worktree_check: false\n",
        encoding="utf-8",
    )
    _git(repo2, "add", "-A")
    _git(repo2, "commit", "-m", "init2")

    srv = eos_site.create_live_server(
        repo,
        port=0,
        exclude_private=True,
        writable=False,
        repos=[repo, repo2],
        epic_mod=epic_mod,
    )
    try:
        # 1. Live leaderboard with exclude_private=True strips private PRV-01 ($9.99 / secret-private-model)
        st, data = _dispatch(srv, "GET", "/api/finops/leaderboard?share_card=1&anonymize=1")
        assert st == 200
        assert data["ok"] is True
        assert data["summary"]["total_verified_cards"] == 1
        assert abs(data["summary"]["verified_cost_usd"] - 0.40) < 1e-6
        assert abs(data["summary"]["rework_cost_usd"] - 0.25) < 1e-6
        assert len(data["rows"]) == 1
        row = data["rows"][0]
        assert row["tool"] == "claude"
        assert row["model"] == "claude-sonnet-4-5"
        assert row["cost_source_summary"]["primary"] == "explicit"

        share_md = data.get("share_card_markdown") or ""
        assert share_md
        assert "secret-private-model" not in share_md
        assert "TOP_SECRET_FINOPS_CARD" not in share_md
        assert "secret_ops" not in share_md
        assert ".eos-local/" not in share_md
        assert "/Users/" not in share_md

        # 2. Enriched /api/board includes compact privacy-safe finops_summary
        bst, bdata = _dispatch(srv, "GET", "/api/board")
        assert bst == 200
        assert "finops_summary" in bdata
        assert bdata["finops_summary"]["total_verified_cards"] == 1
        assert "secret-private-model" not in json.dumps(bdata["finops_summary"])
        assert ".eos-local/" not in json.dumps(bdata["finops_summary"])

        # 3. ?repo= routing & ?epic= filter
        r2_st, r2_data = _dispatch(srv, "GET", "/api/finops/leaderboard?repo=empty-finops")
        assert r2_st == 200
        assert r2_data["rows"] == []
        bad_host_st, _ = _dispatch(srv, "GET", "/api/finops/leaderboard", host="evil.example.com:8000")
        assert bad_host_st == 403
    finally:
        srv.server_close()

    # 4. Static build_site(exclude_private=True) and export_public_progress() leak ZERO FinOps private/local data
    site_out = tmp_path / "static_finops"
    build_res = eos_site.build_site(repo, site_out, exclude_private=True, epic_mod=epic_mod)
    snap_txt = Path(build_res["snapshot_path"]).read_text(encoding="utf-8")
    assert ".eos-local/" not in snap_txt
    for p in (build_res["index_path"], build_res["snapshot_path"]):
        txt = Path(p).read_text(encoding="utf-8")
        assert "/api/finops/leaderboard" not in txt
        assert "finops_rollup" not in txt
        assert "usage_ledger" not in txt
        assert ".eos-local/streams/secret_ops" not in txt
        assert ".eos-local/attempts/" not in txt
        assert "secret-private-model" not in txt
        assert "TOP_SECRET_FINOPS_CARD" not in txt

    pub_out = tmp_path / "pub_finops"
    pub_res = eos_site.export_public_progress(repo, pub_out, with_embed=True, epic_mod=epic_mod)
    for key in ("status_path", "widget_path", "embed_path"):
        txt = Path(pub_res[key]).read_text(encoding="utf-8")
        assert "/api/finops/leaderboard" not in txt
        assert "finops_rollup" not in txt
        assert "usage_ledger" not in txt
        assert "secret-private-model" not in txt


def test_local_chat_assistant_finops_and_eos_top_intents(tmp_path: Path) -> None:
    repo = _setup_finops_repo(tmp_path)
    snap = streams.collect_repo_snapshot(repo, exclude_private=True, epic_mod=epic_mod)

    for query in (
        "Show me the finops leaderboard and cost per verified card",
        "Which model has lowest rework cost?",
        "How do I run eos top terminal control room?",
    ):
        res = eos_control.handle_chat_message(repo, snap, query, writable=False)
        assert res["provider"] == "local"
        assert "claude-sonnet-4-5" in res["reply"]
        assert "eos top" in res["reply"].lower()
        assert "secret-private-model" not in res["reply"]
        assert "TOP_SECRET_FINOPS_CARD" not in res["reply"]


def test_frontend_finops_tab_xss_escaping_and_14_locale_rtl_rendering() -> None:
    css_text = (ASSETS_DIR / "styles.css").read_text(encoding="utf-8")
    assert ".finops-kpi-grid" in css_text
    assert ".finops-table-wrap" in css_text
    assert "border-inline-start:" in css_text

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
    textContent: "",
    children: [],
    attrs: {},
    dataset: props.dataset || {},
    style: {},
    get innerHTML() { return htmlBuf; },
    set innerHTML(val) { htmlBuf = String(val == null ? "" : val); },
    setAttribute(k, v) { this.attrs[k] = String(v); },
    getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; },
    appendChild(c) { c.parentNode = this; this.children.push(c); if (c.id) byId.set(c.id, c); return c; },
    removeChild(c) {
      const idx = this.children.indexOf(c);
      if (idx >= 0) this.children.splice(idx, 1);
    },
    get firstChild() { return this.children[0] || null; },
    remove() {},
    focus() {},
    addEventListener() {},
    querySelector(sel) { return (typeof sel === "string" && sel.startsWith("#")) ? (byId.get(sel.slice(1)) || null) : null; },
    querySelectorAll() { return []; },
    classList: { add() {}, remove() {}, toggle() {}, contains() { return false; } },
  };
  Object.assign(el, props);
  if (el.id) byId.set(el.id, el);
  return el;
};

function collectAllText(node) {
  let out = node.textContent || "";
  for (const ch of node.children || []) out += " " + collectAllText(ch);
  return out;
}
function findNodes(node, pred, acc = []) {
  if (pred(node)) acc.push(node);
  for (const ch of node.children || []) findNodes(ch, pred, acc);
  return acc;
}

const root = makeEl("html", { lang: "en-US", dir: "ltr" });
const body = makeEl("body");
const tabsBar = makeEl("div", { className: "tabs-bar" });
const navTabs = makeEl("nav", { className: "tabs" });
for (const t of ["overview", "kanban", "epics", "graphs", "audit", "chronology", "finops"]) {
  navTabs.appendChild(makeEl("button", { id: `tab-${t}`, className: "tab-btn", dataset: { tab: t } }));
}
tabsBar.appendChild(navTabs);
body.appendChild(tabsBar);
const mainEl = makeEl("main", { className: "main" });
for (const p of ["overview", "kanban", "epics", "graphs", "audit", "chronology", "finops", "board"]) {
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

const doc = {
  body,
  documentElement: root,
  getElementById: (id) => byId.get(id) || null,
  createElement: (tag) => makeEl(tag),
  createTextNode: (txt) => ({ tagName: "#TEXT", textContent: String(txt || ""), children: [] }),
  querySelector: (sel) => (sel === ".tabs-bar" ? tabsBar : sel === "main.main" ? mainEl : null),
  querySelectorAll: () => [],
  addEventListener() {},
};
const win = {
  location: { hash: "#finops", search: "", pathname: "/", href: "http://127.0.0.1:8765/" },
  history: { replaceState() {} },
  localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
  __EOS_SNAPSHOT__: { meta: { repo_id: "r", enabled_modules: [], counts: {} }, streams: [], epics: [], items: [], decisions: [], owner_inbox: [], dag: { nodes: [], edges: [] }, knowledge: { nodes: [], edges: [] }, audit: {} },
  __EOS_RUNTIME__: { live_api: "/api/snapshot.json", writable: false, finops_leaderboard_api: "/api/finops/leaderboard" },
  __EOS_I18N_META__: localesMeta,
  __EOS_I18N_EN__: bundles.en,
  __EOS_I18N_BUNDLES__: bundles,
  addEventListener() {},
};
const sandbox = {
  window: win, document: doc, navigator: { languages: ["en-US"], language: "en-US" },
  localStorage: win.localStorage, history: win.history, HTMLDialogElement: function() {},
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
  const xss = "<img src=x onerror=alert(1)>";
  const host = byId.get("panel-finops");
  const lbData = {
    ok: true,
    pricing_status: { uses_fallback: true, is_stale: true, effective_date: "2026-01-01", stale_after_days: 90 },
    summary: {
      total_verified_cards: 2,
      verified_cost_usd: 0.45,
      rework_cost_usd: 0.15,
      unattributed_cost_usd: 0.05,
      first_pass_verify_rate: 0.5,
      retry_loop_rate: 0.25,
      median_cycle_seconds: 120,
    },
    rows: [
      {
        tool: "claude",
        model: `claude-${xss}`,
        model_family: "anthropic",
        verified_cards: 2,
        cost_per_verified_card_usd: 0.225,
        verified_cost_usd: 0.45,
        rework_cost_usd: 0.15,
        unattributed_cost_usd: 0.05,
        first_pass_verify_rate: 0.5,
        retry_loop_rate: 0.25,
        median_cycle_seconds: 120,
        cost_source_summary: { primary: "estimated_fallback" },
        sample_size_warning: "n=2 (<5)",
      },
    ],
    by_stage: [
      { stage: "S1", verified_cards: 2, verified_cost_usd: 0.45, rework_cost_usd: 0.15, first_pass_verify_rate: 0.5, median_cycle_seconds: 120 },
    ],
  };

  for (const m of localesMeta) {
    await app.setLocale(m.code);
    assert.strictEqual(doc.documentElement.dir, m.direction);
    app.renderFinopsLeaderboardDom(host, lbData, { onRefresh() {}, onCopyShare() {} });
    const htmlNodes = findNodes(host, (n) => Boolean(n.innerHTML));
    assert.strictEqual(htmlNodes.length, 0, "FinOps panel must NEVER use innerHTML");
    const txt = collectAllText(host);
    assert(txt.includes(bundles[m.code]["finops.title"]));
    assert(txt.includes(bundles[m.code]["finops.copy_share_btn"]));
    assert(txt.includes(bundles[m.code]["finops.source_fallback"]));
    assert(txt.includes(xss), "XSS string safely stored via textContent");
    const ltrNodes = findNodes(host, (n) => n.attrs && n.attrs.dir === "ltr");
    assert(ltrNodes.length >= 1, `Expected dir=ltr on model names in ${m.code}`);
  }

  // Empty-state rendering
  await app.setLocale("en");
  app.renderFinopsLeaderboardDom(host, { ok: true, rows: [], by_stage: [], summary: {}, pricing_status: {} }, {});
  const emptyTxt = collectAllText(host);
  assert(emptyTxt.includes(bundles.en["finops.empty_title"]));
  assert(emptyTxt.includes("usage record"));

  console.log("NODE_FINOPS_14_LOCALES_OK");
}

main().catch((err) => { console.error(err); process.exit(1); });
'''
    proc = subprocess.run([node_bin, "-"], input=node_script, cwd=str(ROOT), capture_output=True, text=True)
    assert proc.returncode == 0, f"Node failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    assert "NODE_FINOPS_14_LOCALES_OK" in proc.stdout
