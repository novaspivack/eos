"""Tests for EPIC_021_PRF S2-02: Dashboard PR Proof Readiness Preview,
Public Export Privacy Isolation, XSS Escaping, and 14-Language RTL Localization.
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


def _setup_proof_repo(tmp_path: Path, *, with_github_bridge: bool = True) -> tuple[Path, Path]:
    repo = tmp_path / "proof_dash_repo"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Tester")
    _git(repo, "config", "user.email", "tester@example.com")
    mods = ["github_bridge"] if with_github_bridge else []
    install_mod.install(repo, modules=mods, with_starter=False)

    cfg_path = repo / "eos" / "eos_repo_config.yaml"
    cfg_txt = (
        "repo_id: proof-dash-repo\n"
        "approval_authority: Owner\n"
        "worktree:\n  enabled: false\n"
        "validate:\n  worktree_check: false\n"
        "streams:\n"
        "  - id: epics\n"
        "    title: Epics\n"
        "    kind: epics_dir\n"
        "    category: epics\n"
        "    path: specs\n"
    )
    if with_github_bridge:
        cfg_txt += "modules:\n  - github_bridge\n"
    cfg_path.write_text(cfg_txt, encoding="utf-8")

    ep_dir = repo / "specs" / "EPIC_001_TST"
    epic_mod.init_epic(ep_dir, "EPIC_001_TST", "Proof Readiness Epic", light=False)
    (ep_dir / "evidence").mkdir(parents=True, exist_ok=True)

    (repo / "src").mkdir(exist_ok=True)
    (repo / "src" / "main.py").write_text("print('ok')\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "initial")

    # Verified done card S1-01
    log_path = ep_dir / "evidence" / "verify-S1-01.log"
    log_path.write_text(
        "EOS Verification Receipt (v1.4.0)\n"
        "Card: S1-01\n"
        "Epic: EPIC_001_TST\n"
        "Agent: worker-gemini\n"
        "Git HEAD: abcdef1\n"
        "Command: pytest -q\n"
        "Status: PASS\n"
        "Exit Code: 0\n"
        "Finished (UTC): 2026-12-08T12:00:00Z\n"
        "Duration (s): 0.5\n",
        encoding="utf-8",
    )
    digest = hashlib.sha256(log_path.read_bytes()).hexdigest()
    (ep_dir / "_eos" / "work" / "S1-01.md").write_text(
        "---\n"
        "id: S1-01\n"
        "title: \"Verified public card\"\n"
        "stage: S1\n"
        "status: done\n"
        "agent: worker-gemini\n"
        "skeptic_by: verifier-claude\n"
        "writer_model_family: gemini\n"
        "auditor_model_family: claude\n"
        "owns_paths: [src/main.py]\n"
        "external_refs:\n"
        "  - https://github.com/example/repo/issues/42\n"
        "evidence:\n"
        "  - evidence/verify-S1-01.log\n"
        "evidence_hashes:\n"
        f"  evidence/verify-S1-01.log: sha256:{digest}\n"
        "---\n\n## Acceptance\n\n- [x] Verified\n",
        encoding="utf-8",
    )

    # Private visibility card inside public epic (MUST NOT leak when exclude_private=True)
    secret_tok = "ghp_" + "AbCdEfGhIjKlMnOpQrStUvWxYz123456"
    (ep_dir / "_eos" / "work" / "S1-99.md").write_text(
        "---\n"
        "id: S1-99\n"
        f"title: \"SECRET_PRIVATE_CARD_TITLE_{secret_tok}\"\n"
        "stage: S1\n"
        "status: done\n"
        "visibility: private\n"
        "owns_paths: [.eos-local/private_proof_secret.yaml]\n"
        "external_refs:\n"
        "  - https://github.com/example/private-repo/issues/99\n"
        "---\n\n## Scope\n\nPrivate work.\n",
        encoding="utf-8",
    )

    # Private local stream
    priv_ep = repo / ".eos-local" / "streams" / "crm" / "EPIC_090_CRM"
    epic_mod.init_epic(priv_ep, "EPIC_090_CRM", "Private CRM", light=False)
    (priv_ep / "_eos" / "work" / "CRM-01.md").write_text(
        "---\n"
        "id: CRM-01\n"
        "title: \"PRIVATE_STREAM_CARD_CRM_01\"\n"
        "stage: CRM\n"
        "status: todo\n"
        "---\n",
        encoding="utf-8",
    )
    local_cfg = repo / ".eos-local" / "eos_local_streams.yaml"
    local_cfg.parent.mkdir(parents=True, exist_ok=True)
    local_cfg.write_text(
        "streams:\n"
        "  - id: crm\n"
        "    title: CRM\n"
        "    kind: epic_stream\n"
        "    category: crm\n"
        "    path: .eos-local/streams/crm/EPIC_090_CRM\n"
        "    private: true\n",
        encoding="utf-8",
    )

    return repo, ep_dir


def test_site_snapshot_exposes_proof_readiness_and_strips_private_on_exclude_private(
    tmp_path: Path,
) -> None:
    repo, _ = _setup_proof_repo(tmp_path, with_github_bridge=True)

    # 1. With exclude_private=False, private card title is redacted and proof_readiness is exposed in both places
    snap_full = eos_site.site_snapshot(repo, exclude_private=False, epic_mod=epic_mod)
    assert "proof_readiness" in snap_full
    assert "proof_readiness" in snap_full["modules"]["github_bridge"]
    assert snap_full["proof_readiness"] == snap_full["modules"]["github_bridge"]["proof_readiness"]
    assert snap_full["proof_readiness"]["ready_cards"] == 1
    assert "SECRET_PRIVATE_CARD_TITLE" not in json.dumps(snap_full["proof_readiness"])
    assert "ghp_" not in json.dumps(snap_full["proof_readiness"])

    # 2. With exclude_private=True, private cards and private linked_cards are completely stripped
    snap_pub = eos_site.site_snapshot(repo, exclude_private=True, epic_mod=epic_mod)
    pr_pub = snap_pub["proof_readiness"]
    assert pr_pub["total_cards"] == 1
    assert [c["id"] for c in pr_pub["cards"]] == ["S1-01"]
    assert snap_pub["modules"]["github_bridge"]["proof_readiness"] == pr_pub
    assert [c["id"] for c in snap_pub["modules"]["github_bridge"]["linked_cards"]] == ["S1-01"]
    serialized_pub = json.dumps(snap_pub)
    assert "S1-99" not in serialized_pub
    assert "CRM-01" not in serialized_pub
    assert "SECRET_PRIVATE_CARD_TITLE" not in serialized_pub
    assert "PRIVATE_STREAM_CARD_CRM_01" not in serialized_pub
    assert ".eos-local/" not in serialized_pub
    assert "ghp_" not in serialized_pub

    # 3. Static build_site(exclude_private=True) and export_public_progress() leak zero private/secret data
    site_out = tmp_path / "site_out"
    build_res = eos_site.build_site(repo, site_out, exclude_private=True, epic_mod=epic_mod)
    snap_txt = Path(build_res["snapshot_path"]).read_text(encoding="utf-8")
    assert ".eos-local/" not in snap_txt
    assert "CRM-01" not in snap_txt
    for p in (build_res["index_path"], build_res["snapshot_path"]):
        txt = Path(p).read_text(encoding="utf-8")
        assert "S1-99" not in txt
        assert "PRIVATE_STREAM_CARD_CRM_01" not in txt
        assert "SECRET_PRIVATE_CARD_TITLE" not in txt
        assert "ghp_" not in txt
        assert "private_proof_secret.yaml" not in txt

    pub_out = tmp_path / "pub_out"
    pub_res = eos_site.export_public_progress(repo, pub_out, with_embed=True, epic_mod=epic_mod)
    for key in ("status_path", "widget_path", "embed_path"):
        txt = Path(pub_res[key]).read_text(encoding="utf-8")
        assert "S1-99" not in txt
        assert "CRM-01" not in txt
        assert "SECRET_PRIVATE_CARD_TITLE" not in txt
        assert "ghp_" not in txt
        assert ".eos-local/" not in txt

    # 4. Live server /api/snapshot.json with exclude_private=True also strips S1-99
    srv = eos_site.create_live_server(repo, port=0, exclude_private=True, writable=False, epic_mod=epic_mod)
    try:
        st, body = _dispatch(srv, "GET", "/api/snapshot.json")
        assert st == 200
        assert [c["id"] for c in body["proof_readiness"]["cards"]] == ["S1-01"]
        assert "S1-99" not in json.dumps(body)
    finally:
        srv.server_close()


def test_site_snapshot_without_github_bridge_still_provides_top_level_proof_readiness(
    tmp_path: Path,
) -> None:
    repo, _ = _setup_proof_repo(tmp_path, with_github_bridge=False)
    snap = eos_site.site_snapshot(repo, exclude_private=True, epic_mod=epic_mod)
    assert "proof_readiness" in snap
    assert snap["proof_readiness"]["ready_cards"] == 1
    assert "github_bridge" not in (snap.get("modules") or {})


def test_frontend_pr_proof_ui_xss_escaping_and_14_locale_rtl_rendering() -> None:
    css_text = (ASSETS_DIR / "styles.css").read_text(encoding="utf-8")
    assert ".proof-readiness-panel" in css_text
    assert ".proof-cmd-code" in css_text
    assert "border-inline-start:" in css_text
    assert "direction: ltr;" in css_text
    assert "unicode-bidi: isolate;" in css_text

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
    set innerHTML(val) {
      htmlBuf = String(val == null ? "" : val);
      const idMatches = htmlBuf.matchAll(/\bid="([^"]+)"/g);
      for (const m of idMatches) {
        if (!byId.has(m[1])) makeEl("div", { id: m[1] });
      }
    },
    setAttribute(k, v) { this.attrs[k] = String(v); },
    getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; },
    appendChild(c) { c.parentNode = this; this.children.push(c); if (c.id) byId.set(c.id, c); return c; },
    removeChild(c) {},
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

const doc = {
  body,
  documentElement: root,
  getElementById: (id) => byId.get(id) || null,
  createElement: (tag) => makeEl(tag),
  querySelector: (sel) => (sel === ".tabs-bar" ? tabsBar : sel === "main.main" ? mainEl : null),
  querySelectorAll: () => [],
  addEventListener() {},
};
const win = {
  location: { hash: "#overview", search: "", pathname: "/", href: "http://127.0.0.1:8765/" },
  history: { replaceState() {} },
  localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
  __EOS_SNAPSHOT__: {
    meta: { repo_id: "r", enabled_modules: ["github_bridge"], counts: {} },
    streams: [], epics: [], items: [], decisions: [], owner_inbox: [],
    dag: { nodes: [], edges: [] }, knowledge: { nodes: [], edges: [] }, audit: {},
  },
  __EOS_RUNTIME__: { live_api: "/api/snapshot.json", writable: false },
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
  // 1. Classify all readiness states
  const clsPass = app.classifyCardProofReadiness({ proof_ready: true, has_valid_receipt: true, hash_matches: true, has_owns_paths: true, cross_model_distinct: true, same_model_self_audit: false }, {});
  assert.strictEqual(clsPass.code, "pass");
  assert.strictEqual(clsPass.label, bundles.en["proof.status_pass"]);

  const clsMissing = app.classifyCardProofReadiness({ proof_ready: false, has_valid_receipt: false, hash_matches: false, issues: ["missing_verify_receipt"] }, {});
  assert.strictEqual(clsMissing.code, "missing_receipt");

  const clsProt = app.classifyCardProofReadiness({ proof_ready: false, issues: ["protected_path"] }, {});
  assert.strictEqual(clsProt.code, "protected_path");

  const clsCm = app.classifyCardProofReadiness({ proof_ready: true, has_valid_receipt: true, hash_matches: true, has_owns_paths: true, cross_model_distinct: false, same_model_self_audit: true }, { require_cross_model: true });
  assert.strictEqual(clsCm.code, "needs_cross_model");
  assert.strictEqual(clsCm.sameModelNotice, true);

  const clsUnowned = app.classifyCardProofReadiness({ proof_ready: false, has_valid_receipt: true, hash_matches: true, has_owns_paths: false, issues: ["empty_owns_paths"] }, {});
  assert.strictEqual(clsUnowned.code, "unowned_diff");

  // 2. XSS escaping in github_bridge module view & card detail panel
  const xss = '<img src=x onerror=alert(1)>';
  const testSnap = {
    meta: { repo_id: "r", enabled_modules: ["github_bridge"], counts: {} },
    proof_readiness: {
      total_cards: 1, done_cards: 1, ready_cards: 1, blocked_cards: 0,
      missing_receipts: 0, stale_or_invalid_receipts: 0, cross_model_cards: 0, self_audit_cards: 1,
      config: { strict_scope: false, require_cross_model: false, require_head_match: true },
      cards: [{
        epic: "EPIC_001_TST", id: "S1-01", title: xss, status: "done",
        is_private: false, proof_ready: true, has_valid_receipt: true, hash_matches: true,
        has_owns_paths: true, cross_model_distinct: false, same_model_self_audit: true, issues: [],
      }],
    },
    modules: {
      github_bridge: {
        summary: { epics_with_links: 1, linked_cards: 1, open_linked_cards: 0, done_linked_cards: 1 },
        linked_cards: [{ epic: "EPIC_001_TST", id: "S1-01", title: xss, status: "done" }],
      },
    },
  };
  testSnap.modules.github_bridge.proof_readiness = testSnap.proof_readiness;

  const modHtml = app.renderGithubBridgeModuleBody(testSnap.modules.github_bridge, testSnap);
  assert(!modHtml.includes("<img "), "Raw <img tag must be escaped");
  assert(modHtml.includes("&lt;img src=x onerror=alert(1)&gt;"), "Escaped XSS payload expected");
  assert(modHtml.includes("python3 eos/epic.py check-pr --strict"));
  assert(modHtml.includes("novaspivack/eos/.github/workflows/eos-pr-proof-reusable.yml@v1"));
  assert(modHtml.includes("pull-requests: write"));
  assert(!modHtml.includes("steps: [{ uses: novaspivack/eos/actions/eos-proof-check@v1 }]"));
  assert(modHtml.includes('dir="ltr"'));

  const panelHtml = app.renderProofReadinessCardPanelHtml({ epic_id: "EPIC_001_TST", id: "S1-01" }, testSnap);
  assert(panelHtml.includes(bundles.en["proof.same_model_notice"]));
  assert(panelHtml.includes("python3 eos/epic.py check-pr --strict"));

  // 3. All 14 locales + RTL (ar, he)
  const escHtml = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  for (const m of localesMeta) {
    await app.setLocale(m.code);
    assert.strictEqual(doc.documentElement.dir, m.direction);
    const localizedHtml = app.renderGithubBridgeModuleBody(testSnap.modules.github_bridge, testSnap);
    assert(localizedHtml.includes(escHtml(bundles[m.code]["proof.setup_heading"])), `Missing localized heading for ${m.code}`);
    assert(localizedHtml.includes(escHtml(bundles[m.code]["proof.copy_cli_btn"])), `Missing copy CTA for ${m.code}`);
    assert(localizedHtml.includes('dir="ltr"'), `Command snippet must retain dir=ltr in ${m.code}`);
  }
  console.log("NODE_PR_PROOF_14_LOCALES_OK");
}

main().catch((err) => { console.error(err); process.exit(1); });
'''
    proc = subprocess.run([node_bin, "-"], input=node_script, cwd=str(ROOT), capture_output=True, text=True)
    assert proc.returncode == 0, f"Node failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    assert "NODE_PR_PROOF_14_LOCALES_OK" in proc.stdout


def test_pr_proof_workflow_snippet_matches_reusable_example() -> None:
    app_js = (ASSETS_DIR / "app.js").read_text(encoding="utf-8")
    m = __import__("re").search(
        r"const PR_PROOF_WORKFLOW_SNIPPET = \[(.*?)\]\.join\(\"\\n\"\);",
        app_js,
        __import__("re").DOTALL,
    )
    assert m is not None, "PR_PROOF_WORKFLOW_SNIPPET not found in app.js"
    lines = json.loads("[" + m.group(1).strip().rstrip(",") + "]")
    snippet_yaml = yaml.safe_load("\n".join(lines))
    example_yaml = yaml.safe_load((ROOT / "examples" / "ci" / "eos-pr-proof.yml").read_text(encoding="utf-8"))
    assert snippet_yaml == example_yaml
    assert snippet_yaml["jobs"]["eos-proof"]["uses"] == "novaspivack/eos/.github/workflows/eos-pr-proof-reusable.yml@v1"
    assert snippet_yaml["permissions"]["contents"] == "read"
    assert snippet_yaml["permissions"]["pull-requests"] == "write"



def test_attach_proof_readiness_recounts_external_github_issue_and_progress_map_hold_scope() -> None:
    snap = {
        "modules": {
            "github_bridge": {
                "summary": {"epics_with_links": 2, "linked_cards": 2, "open_linked_cards": 1, "done_linked_cards": 1, "external_github_created": 2},
                "linked_cards": [
                    {"epic": "EPIC_001_PUB", "id": "S1-01", "status": "done", "is_private": False, "created_by": "external-github-issue"},
                    {"epic": "[REDACTED PRIVATE EPIC]", "id": "S1-02", "status": "todo", "is_private": True, "created_by": "[redacted]"},
                ],
                "proof_readiness": {"total_cards": 1, "cards": []},
            }
        }
    }
    res = eos_site._attach_proof_readiness(snap, ROOT, exclude_private=True)
    assert res["modules"]["github_bridge"]["summary"]["external_github_created"] == 1
    assert res["modules"]["github_bridge"]["summary"]["linked_cards"] == 1

    # Verify i18n keys for hold: true ('Paused (On Hold)') and Active Epics option exist across all 14 locales
    locales = json.loads((ASSETS_DIR / "i18n" / "locales.json").read_text(encoding="utf-8"))
    for loc in locales:
        cat = json.loads((ASSETS_DIR / "i18n" / f"{loc['code']}.json").read_text(encoding="utf-8"))
        assert cat.get("card.paused_on_hold")
        assert "{count}" in (cat.get("progress_map.active_epics_option") or "")
