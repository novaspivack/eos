"""Tests for SwarmCNS v2.3.0 Dashboard Chains & Follow-On Ledger API, Privacy, i18n, and DOM UI."""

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
if str(FRAMEWORK) not in sys.path:
    sys.path.insert(0, str(FRAMEWORK))

import cns_chain  # noqa: E402
import cns_followon  # noqa: E402
import cns_site  # noqa: E402
import epic  # noqa: E402


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def _make_repo(tmp_path: Path, name: str = "chain_dash_repo") -> Path:
    repo = (tmp_path / name).resolve()
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Tester")
    _git(repo, "config", "user.email", "tester@example.com")
    cns_dir = repo / ".cns"
    cns_dir.mkdir(exist_ok=True)
    (cns_dir / "cns_repo_config.yaml").write_text(
        f"repo_id: {name}\n"
        "approval_authority: Owner\n"
        "worktree:\n  enabled: false\n"
        "validate:\n  worktree_check: false\n",
        encoding="utf-8",
    )
    (repo / "README.md").write_text(f"# {name}\n", encoding="utf-8")
    epic.init_epic(repo / "specs" / "EPIC_001_TST", "EPIC_001_TST", "Test Epic", light=True)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "init")
    return repo


def _dispatch(
    server: Any,
    method: str,
    path: str,
    *,
    body_json: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    host_header: str | None = None,
) -> tuple[int, Any]:
    port = server.server_address[1]
    req_hdrs = {"Host": host_header if host_header is not None else f"127.0.0.1:{port}"}
    body_bytes = b""
    if body_json is not None:
        body_bytes = json.dumps(body_json).encode("utf-8")
        req_hdrs["Content-Type"] = "application/json"
        req_hdrs["Content-Length"] = str(len(body_bytes))
    if headers:
        req_hdrs.update(headers)

    class _FakeSocket:
        def __init__(self, req_bytes: bytes) -> None:
            self._in = io.BytesIO(req_bytes)
            self._out = io.BytesIO()

        def makefile(self, mode: str, *args: object, **kwargs: object) -> Any:
            return self._in if "r" in mode else self._out

        def sendall(self, data: bytes) -> None:
            self._out.write(data)

        def close(self) -> None:
            return None

    req_lines = [f"{method} {path} HTTP/1.1"]
    for k, v in req_hdrs.items():
        req_lines.append(f"{k}: {v}")
    req_lines.append("")
    req_bytes = ("\r\n".join(req_lines) + "\r\n").encode("utf-8") + body_bytes
    fake_sock = _FakeSocket(req_bytes)
    server.RequestHandlerClass(fake_sock, ("127.0.0.1", 55555), server)
    resp_raw = fake_sock._out.getvalue()

    class _FakeRespSock:
        def __init__(self, data: bytes) -> None:
            self._bio = io.BytesIO(data)

        def makefile(self, mode: str, *args: object, **kwargs: object) -> Any:
            return self._bio

    resp = http.client.HTTPResponse(_FakeRespSock(resp_raw))  # type: ignore[arg-type]
    resp.begin()
    resp_body = resp.read()
    ctype = resp.getheader("Content-Type") or ""
    if "application/json" in ctype:
        return resp.status, json.loads(resp_body.decode("utf-8"))
    return resp.status, resp_body.decode("utf-8", errors="replace")


def _extract_runtime(html_body: str) -> dict[str, Any]:
    m_rt = re.search(r"window\.__EOS_RUNTIME__\s*=\s*(\{.*?\});", html_body, re.DOTALL)
    assert m_rt, "Missing window.__EOS_RUNTIME__ in index HTML"
    return json.loads(m_rt.group(1))


def _sample_manifest(chain_id: str, *, visibility: str = "public", title: str = "Sample Chain") -> dict[str, Any]:
    return {
        "schema_version": 1,
        "chain_id": chain_id,
        "title": title,
        "mode": "background",
        "visibility": visibility,
        "worktree_mode": "none",
        "streams": [
            {
                "id": "s1-core",
                "title": "Core stream",
                "adapter": "print_only",
                "prompt": "Run core verification",
                "owns_paths": ["README.md"],
            }
        ],
    }


def test_forbidden_public_keys_and_static_export_scrub(tmp_path: Path) -> None:
    for key in ("chains", "chain_runs", "followons", "followon_ledger", "strategy_digest"):
        assert key in cns_site._FORBIDDEN_PUBLIC_KEYS
    hits = cns_site._find_forbidden_public_keys(
        {
            "chains": [{"chain_id": "c1"}],
            "followons": [{"id": "FO-1"}],
            "strategy_digest": "secret",
        }
    )
    assert any("chains" in h for h in hits)
    assert any("followons" in h for h in hits)
    assert any("strategy_digest" in h for h in hits)

    repo = _make_repo(tmp_path, "static_scrub_repo")
    cns_chain.plan_chain(repo, _sample_manifest("pub-chain"), save=True)
    cns_followon.add_followon(repo, kind="decision", title="Local decision", created_by="owner")

    out_dir = tmp_path / "static_out"
    res = cns_site.build_site(repo, out_dir, exclude_private=True, epic_mod=epic)
    html_text = Path(res["index_path"]).read_text(encoding="utf-8")
    rt_cfg = _extract_runtime(html_text)
    assert rt_cfg["chains_status_api"] is None
    assert rt_cfg["chains_control_api"] is None
    assert rt_cfg["followons_api"] is None
    assert rt_cfg["followons_add_api"] is None
    assert rt_cfg["followons_resolve_api"] is None
    assert rt_cfg["followons_promote_api"] is None

    snap_json = json.loads(Path(res["snapshot_path"]).read_text(encoding="utf-8"))
    for k in ("chains", "chain_runs", "followons", "followon_ledger", "strategy_digest"):
        assert k not in snap_json

    pub_dir = tmp_path / "public_export_out"
    cns_site.export_public_progress(repo, pub_dir, epic_mod=epic)
    pub_json = json.loads((pub_dir / "public-status.json").read_text(encoding="utf-8"))
    assert cns_site._find_forbidden_public_keys(pub_json) == []


def test_http_get_chains_followons_repo_isolation_and_privacy(tmp_path: Path) -> None:
    repo_a = _make_repo(tmp_path, "repo_alpha")
    repo_b = _make_repo(tmp_path, "repo_beta")

    cns_chain.plan_chain(repo_a, _sample_manifest("alpha-pub", visibility="public"), save=True)
    cns_chain.plan_chain(repo_a, _sample_manifest("alpha-priv", visibility="local_private"), save=True)
    cns_followon.add_followon(
        repo_a,
        kind="decision",
        title="Alpha public decision",
        visibility="public",
        unblocks_chain="alpha-pub",
        created_by="worker-a",
    )
    cns_followon.add_followon(
        repo_a,
        kind="bug",
        title="Alpha private secret bug",
        visibility="local_private",
        created_by="worker-a",
    )
    cns_followon.add_followon(
        repo_b,
        kind="explicit",
        title="Beta explicit followon",
        visibility="public",
        created_by="worker-b",
    )

    srv = cns_site.create_live_server(
        repo_a,
        host="127.0.0.1",
        port=0,
        writable=True,
        exclude_private=False,
        repos=[repo_a, repo_b],
        epic_mod=epic,
    )
    try:
        st_bad_repo, bad_repo_body = _dispatch(srv, "GET", "/api/chains/status?repo=nonexistent")
        assert st_bad_repo == 404
        assert bad_repo_body["error"] == "unknown_repo"

        st_bad_fo_repo, bad_fo_body = _dispatch(srv, "GET", "/api/followons?repo=nonexistent")
        assert st_bad_fo_repo == 404
        assert bad_fo_body["error"] == "unknown_repo"

        st_all, body_all = _dispatch(srv, "GET", "/api/chains/status")
        assert st_all == 200 and body_all["ok"] is True
        ids_all = {c["chain_id"] for c in body_all["chains"]}
        assert ids_all == {"alpha-pub", "alpha-priv"}
        pub_ch = next(c for c in body_all["chains"] if c["chain_id"] == "alpha-pub")
        assert pub_ch["status"] == "planned"
        assert pub_ch["approval_digest_status"] == "unapproved"
        assert len(pub_ch["draft_sha256"]) == 64

        st_priv, body_priv = _dispatch(srv, "GET", "/api/chains/status?exclude_private=1")
        assert st_priv == 200 and body_priv["exclude_private"] is True
        ids_priv = {c["chain_id"] for c in body_priv["chains"]}
        assert ids_priv == {"alpha-pub"}
        assert body_priv["active_pids"] == []

        st_fo_all, fo_all = _dispatch(srv, "GET", "/api/followons")
        assert st_fo_all == 200 and fo_all["ok"] is True
        assert {it["title"] for it in fo_all["items"]} == {
            "Alpha public decision",
            "Alpha private secret bug",
        }
        assert fo_all["open_decisions_count"] == 1
        assert fo_all["unblocked_chains"] == ["alpha-pub"]

        st_fo_priv, fo_priv = _dispatch(srv, "GET", "/api/followons?exclude_private=1")
        assert st_fo_priv == 200 and fo_priv["exclude_private"] is True
        assert [it["title"] for it in fo_priv["items"]] == ["Alpha public decision"]

        st_beta, fo_beta = _dispatch(srv, "GET", "/api/followons?repo=repo_beta")
        assert st_beta == 200 and fo_beta["repo_id"] == "repo_beta"
        assert [it["title"] for it in fo_beta["items"]] == ["Beta explicit followon"]
    finally:
        srv.server_close()

    # Server-level exclude_private=True cannot be overridden by query param.
    srv_pub_only = cns_site.create_live_server(
        repo_a,
        host="127.0.0.1",
        port=0,
        writable=False,
        exclude_private=True,
        epic_mod=epic,
    )
    try:
        st_ep_ch, ep_ch = _dispatch(srv_pub_only, "GET", "/api/chains/status?exclude_private=0")
        assert st_ep_ch == 200 and ep_ch["exclude_private"] is True
        assert {c["chain_id"] for c in ep_ch["chains"]} == {"alpha-pub"}

        st_ep_fo, ep_fo = _dispatch(srv_pub_only, "GET", "/api/followons?exclude_private=0")
        assert st_ep_fo == 200 and ep_fo["exclude_private"] is True
        assert [it["title"] for it in ep_fo["items"]] == ["Alpha public decision"]
    finally:
        srv_pub_only.server_close()


def test_http_post_security_gates_readonly_forced_readonly_host_and_csrf(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, "post_gates_repo")
    routes = (
        ("/api/chains/control", {"action": "tick"}),
        ("/api/followons/add", {"kind": "explicit", "title": "Check gate"}),
        ("/api/followons/resolve", {"followon_id": "FO-1", "action": "done"}),
        ("/api/followons/promote", {"followon_id": "FO-1"}),
    )

    # 1. Read-only server rejects all 4 POST routes with 405
    srv_ro = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=False, epic_mod=epic)
    try:
        for path, payload in routes:
            st, body = _dispatch(srv_ro, "POST", path, body_json=payload)
            assert st == 405, f"Expected 405 for read-only {path}, got {st}: {body}"
    finally:
        srv_ro.server_close()

    # 2. Writable server enforces Host, CSRF, and forced_readonly
    srv_wr = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic)
    try:
        for path, payload in routes:
            st_host, _ = _dispatch(srv_wr, "POST", path, body_json=payload, host_header="evil.example.com")
            assert st_host == 403, f"Expected 403 bad Host on {path}, got {st_host}"

            st_csrf, _ = _dispatch(srv_wr, "POST", path, body_json=payload)
            assert st_csrf == 403, f"Expected 403 missing CSRF on {path}, got {st_csrf}"

            st_bad_csrf, _ = _dispatch(
                srv_wr,
                "POST",
                path,
                body_json=payload,
                headers={"X-SwarmCNS-CSRF": "wrong-token"},
            )
            assert st_bad_csrf == 403, f"Expected 403 wrong CSRF on {path}, got {st_bad_csrf}"

        # Simulate forced_readonly=True (untrusted repo context)
        srv_ro_forced = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic)
        try:
            # Find primary context and mark forced_readonly
            st_html, html_body = _dispatch(srv_ro_forced, "GET", "/")
            assert st_html == 200
            csrf = _extract_runtime(html_body)["csrf_token"]
            for ctx in srv_ro_forced.cns_repo_registry.values():
                ctx.forced_readonly = True
                ctx.writable = False
            for path, payload in routes:
                st_forced, _ = _dispatch(
                    srv_ro_forced,
                    "POST",
                    path,
                    body_json=payload,
                    headers={"X-SwarmCNS-CSRF": csrf},
                )
                assert st_forced == 405, f"Expected 405 under forced_readonly on {path}, got {st_forced}"
        finally:
            srv_ro_forced.server_close()
    finally:
        srv_wr.server_close()


def test_http_post_chain_approve_sha256_tick_cancel_and_followon_parity(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, "parity_repo")
    plan_res = cns_chain.plan_chain(repo, _sample_manifest("wave-chain"), save=True)
    draft_sha = plan_res["manifest_sha256"]
    assert len(draft_sha) == 64

    srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, exclude_private=False, epic_mod=epic)
    try:
        st_html, html_body = _dispatch(srv, "GET", "/")
        assert st_html == 200
        rt_cfg = _extract_runtime(html_body)
        assert rt_cfg["chains_status_api"] == "/api/chains/status"
        assert rt_cfg["chains_control_api"] == "/api/chains/control"
        assert rt_cfg["followons_api"] == "/api/followons"
        assert rt_cfg["followons_add_api"] == "/api/followons/add"
        assert rt_cfg["followons_resolve_api"] == "/api/followons/resolve"
        assert rt_cfg["followons_promote_api"] == "/api/followons/promote"
        csrf = rt_cfg["csrf_token"]
        hdrs = {"X-SwarmCNS-CSRF": csrf}

        # Approve rejects prefix (<64 hex chars) and mismatched 64-char SHA-256
        st_short, short_body = _dispatch(
            srv,
            "POST",
            "/api/chains/control",
            body_json={"action": "approve", "chain_id": "wave-chain", "expected_sha256": draft_sha[:12]},
            headers=hdrs,
        )
        assert st_short == 400 and short_body["error"] == "invalid_expected_sha256"

        bad_sha = ("0" if draft_sha[0] != "0" else "1") + draft_sha[1:]
        st_bad_sha, bad_sha_body = _dispatch(
            srv,
            "POST",
            "/api/chains/control",
            body_json={"action": "approve", "chain_id": "wave-chain", "expected_sha256": bad_sha},
            headers=hdrs,
        )
        assert st_bad_sha == 400 and bad_sha_body["error"] == "chain_control_failed"

        # Exact 64-char SHA-256 approves cleanly
        st_ok_app, ok_app = _dispatch(
            srv,
            "POST",
            "/api/chains/control",
            body_json={"action": "approve", "chain_id": "wave-chain", "expected_sha256": draft_sha},
            headers=hdrs,
        )
        assert st_ok_app == 200 and ok_app["ok"] is True

        # Add a blocking decision follow-on via POST /api/followons/add
        st_add, add_res = _dispatch(
            srv,
            "POST",
            "/api/followons/add",
            body_json={
                "kind": "decision",
                "severity": "P1",
                "title": "Select release branch mode",
                "options": ["Fast-forward", "Squash"],
                "source_epic": "EPIC_001_TST",
                "unblocks_chain": "wave-chain",
            },
            headers=hdrs,
        )
        assert st_add == 200 and add_res["ok"] is True
        dec_fo_id = add_res["followon"]["id"]
        assert add_res["followon"]["created_by"] == "owner"

        # Tick while decision is open -> chain enters awaiting_decision
        st_tick1, tick1 = _dispatch(
            srv,
            "POST",
            "/api/chains/control",
            body_json={"action": "tick", "chain_id": "wave-chain"},
            headers=hdrs,
        )
        assert st_tick1 == 200 and tick1["status"] == "awaiting_decision"

        # Resolve decision via Dashboard POST /api/followons/resolve with record_decision=True
        st_res, res_body = _dispatch(
            srv,
            "POST",
            "/api/followons/resolve",
            body_json={
                "followon_id": dec_fo_id,
                "action": "answer",
                "answer": "Fast-forward",
                "record_decision": True,
            },
            headers=hdrs,
        )
        assert st_res == 200 and res_body["ok"] is True
        assert res_body["followon"]["status"] == "answered"
        assert res_body["followon"]["resolved_via"] == "dashboard"
        assert res_body["decision_id"]

        # Re-tick chain -> unblocked!
        st_tick2, tick2 = _dispatch(
            srv,
            "POST",
            "/api/chains/control",
            body_json={"action": "tick", "chain_id": "wave-chain"},
            headers=hdrs,
        )
        assert st_tick2 == 200 and tick2["status"] != "awaiting_decision"

        # Cancel chain via POST /api/chains/control
        st_cancel, cancel_body = _dispatch(
            srv,
            "POST",
            "/api/chains/control",
            body_json={"action": "cancel", "chain_id": "wave-chain", "reason": "Stop test chain"},
            headers=hdrs,
        )
        assert st_cancel == 200 and cancel_body["status"] == "cancelled"

        # Promote public explicit follow-on to card; defer/drop another; block private -> public epic!
        st_add_pub, add_pub = _dispatch(
            srv,
            "POST",
            "/api/followons/add",
            body_json={"kind": "bug", "severity": "P1", "title": "Fix cache race", "source_epic": "EPIC_001_TST"},
            headers=hdrs,
        )
        assert st_add_pub == 200
        pub_fo_id = add_pub["followon"]["id"]

        st_prom, prom_body = _dispatch(
            srv,
            "POST",
            "/api/followons/promote",
            body_json={"followon_id": pub_fo_id},
            headers=hdrs,
        )
        assert st_prom == 200 and prom_body["ok"] is True
        assert prom_body["card_ref"].startswith("EPIC_001_TST/")
        assert prom_body["followon"]["status"] == "carded"

        # Private follow-on cannot promote into public tracked epic (PRIV-06 -> 403)
        st_add_priv, add_priv = _dispatch(
            srv,
            "POST",
            "/api/followons/add",
            body_json={"kind": "explicit", "title": "Confidential roadmap item", "visibility": "local_private"},
            headers=hdrs,
        )
        assert st_add_priv == 200
        priv_fo_id = add_priv["followon"]["id"]
        st_priv_block, priv_block_body = _dispatch(
            srv,
            "POST",
            "/api/followons/promote",
            body_json={"followon_id": priv_fo_id, "epic": "EPIC_001_TST"},
            headers=hdrs,
        )
        assert st_priv_block == 403
        assert priv_block_body["error"] == "block_private_in_tracked_path"

        # Defer & Drop parity
        st_defer, defer_body = _dispatch(
            srv,
            "POST",
            "/api/followons/resolve",
            body_json={"followon_id": priv_fo_id, "action": "defer", "reason": "Wait for v2.4"},
            headers=hdrs,
        )
        assert st_defer == 200 and defer_body["followon"]["status"] == "deferred"
    finally:
        srv.server_close()


def test_dashboard_chains_followons_node_dom_attention_rtl_and_i18n() -> None:
    i18n_dir = FRAMEWORK / "site_assets" / "i18n"
    locales_meta = json.loads((i18n_dir / "locales.json").read_text(encoding="utf-8"))
    assert len(locales_meta) == 14

    en_cat = json.loads((i18n_dir / "en.json").read_text(encoding="utf-8"))
    cf_keys = [k for k in en_cat if k.startswith(("chains.", "followons."))]
    assert len(cf_keys) >= 60

    for loc in locales_meta:
        code = loc["code"]
        cat = json.loads((i18n_dir / f"{code}.json").read_text(encoding="utf-8"))
        same = 0
        for k in cf_keys:
            assert k in cat and isinstance(cat[k], str) and cat[k].strip(), f"{code}.json missing {k}"
            if cat[k] == en_cat[k]:
                same += 1
        if code != "en":
            assert (1.0 - same / len(cf_keys)) >= 0.90, f"{code}.json translated too few chains/followons keys"

    css_text = (FRAMEWORK / "site_assets" / "styles.css").read_text(encoding="utf-8")
    assert ".board-chains-followons-panel" in css_text
    assert ".chain-status-card" in css_text
    assert ".followon-item" in css_text
    assert "border-inline-start: 3.5px solid" in css_text
    assert re.search(r"@media\s*\(max-width:\s*640px\)\s*\{\s*\.topbar\s*\{\s*position:\s*static;", css_text)
    assert re.search(
        r"#boardChainsFollowonsPanel,\s*\.board-chains-followons-panel\s*\{\s*padding-bottom:\s*5\.5rem;",
        css_text,
    )

    widget_text = (FRAMEWORK / "site_assets" / "cns-widget.js").read_text(encoding="utf-8")
    embed_text = (FRAMEWORK / "site_assets" / "embed.html").read_text(encoding="utf-8")
    assert ".innerHTML" not in widget_text
    assert ".innerHTML" not in embed_text

    node_bin = shutil.which("node")
    if node_bin is None:
        pytest.skip("node not installed")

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
    value: "",
    textContent: "",
    children: [],
    attrs: {},
    dataset: props.dataset || {},
    style: {},
    classList: { add() {}, remove() {}, toggle() {}, contains: () => false },
    get innerHTML() { return htmlBuf; },
    set innerHTML(val) { htmlBuf = String(val == null ? "" : val); },
    setAttribute(k, v) { this.attrs[k] = String(v); },
    getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; },
    appendChild(c) { c.parentNode = this; this.children.push(c); if (c.id) byId.set(c.id, c); return c; },
    removeChild() {},
    insertBefore(c) { c.parentNode = this; this.children.push(c); if (c.id) byId.set(c.id, c); return c; },
    insertAdjacentElement(_pos, c) { if (c && c.id) byId.set(c.id, c); return c; },
    remove() {},
    focus() {},
    scrollIntoView() {},
    showModal() {},
    close() {},
    closest() { return null; },
    addEventListener() {},
    querySelector(sel) {
      if (typeof sel === "string" && sel.startsWith("#")) return byId.get(sel.slice(1)) || null;
      if (sel === ".toast-close-btn") return makeEl("button");
      return null;
    },
    querySelectorAll() { return []; },
  };
  Object.assign(el, props);
  if (el.id) byId.set(el.id, el);
  return el;
};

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
  "globalTrustAlertBanner", "serverReloadBtn", "serverRestartBanner"
]) {
  body.appendChild(makeEl("div", { id }));
}

const baseSnap = {
  meta: { repo_id: "r1", repo_name: "Repo 1", enabled_modules: [], counts: {} },
  streams: [],
  epics: [],
  items: [],
  board: { has_board_activity: true, messages: [] },
};

// 1. Static build mode makes zero network requests
const staticFetchCalls = [];
const staticSandbox = {
  window: {
    location: { hash: "#overview", search: "", pathname: "/", href: "file:///index.html" },
    history: { replaceState() {} },
    localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
    matchMedia: () => ({ matches: false, addEventListener() {} }),
    __EOS_SNAPSHOT__: baseSnap,
    __EOS_LIVE_API__: null,
    __EOS_RUNTIME__: {
      live_api: null,
      writable: false,
      chains_status_api: null,
      chains_control_api: null,
      followons_api: null,
      followons_add_api: null,
      followons_resolve_api: null,
      followons_promote_api: null,
    },
    __EOS_I18N_META__: localesMeta,
    __EOS_I18N_EN__: bundles.en,
    __EOS_I18N_BUNDLES__: bundles,
    addEventListener() {},
  },
  document: {
    body,
    documentElement: makeEl("html", { lang: "en-US", dir: "ltr" }),
    getElementById: (id) => byId.get(id) || null,
    createElement: (tag) => makeEl(tag),
    querySelector: (sel) => (sel === ".tabs-bar" ? tabsBar : sel === ".tabs" ? navTabs : sel === "main.main" ? mainEl : null),
    querySelectorAll: () => [],
    addEventListener() {},
  },
  fetch: async (url) => { staticFetchCalls.push(url); throw new Error("unexpected fetch"); },
  navigator: { languages: ["en-US"], language: "en-US" },
  localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
  history: { replaceState() {} },
  HTMLDialogElement: function() {},
  AbortController,
  ResizeObserver: class { observe() {} disconnect() {} },
  URL, Blob, URLSearchParams, Intl, Map, Set, Array, Object, Number, String, Boolean, Math, Date, RegExp, JSON, Promise, Error,
  setTimeout, clearTimeout, setInterval: () => 1, clearInterval: () => {}, requestAnimationFrame: () => 1, cancelAnimationFrame: () => {}, console,
  module: { exports: {} },
};
staticSandbox.HTMLDialogElement.prototype = { closedBy: "any" };
staticSandbox.globalThis = staticSandbox;
vm.runInNewContext(fs.readFileSync("framework/site_assets/app.js", "utf8"), staticSandbox);
assert.strictEqual(staticFetchCalls.length, 0);
assert(!byId.get("panel-overview").innerHTML.includes("overviewChainsFollowonsAlert"));

// 2. Live writable mode renders chains, follow-ons, attention badge, overview alert, XSS escaping, and POST actions
const fetchCalls = [];
const fullSha = "a".repeat(64);
let chainsPayload = {
  ok: true,
  chains: [
    {
      chain_id: "wave-halted",
      title: "Halted Wave <img src=x onerror=alert(1)>",
      status: "halted_blocked",
      approval_digest_status: "approved",
      mode: "background",
      streams: {
        s1: { id: "s1", status: "failed", adapter: "codex" },
        s1b: { id: "s1b", status: "blocked", adapter: "codex" },
      },
    },
    {
      chain_id: "wave-planned",
      title: "Planned Wave",
      status: "planned",
      approval_digest_status: "unapproved",
      draft_sha256: fullSha,
      mode: "background",
      streams: { s2: { id: "s2", status: "planned", adapter: "print_only" } },
    },
  ],
  summary: { total: 2, active: 0, halted_blocked: 1, awaiting_decision: 0, planned: 1 },
  halted_count: 1,
  sidecar_health: { installed: true, runtime_active: true },
};
let followonsPayload = {
  ok: true,
  items: [
    {
      id: "FO-20261215-001",
      kind: "decision",
      severity: "P1",
      status: "open",
      title: "Pick runner <script>alert(1)</script>",
      summary: "Confirm concurrency cap",
      options: ["2 (Recommended)", "3"],
      unblocks_chain: "wave-halted",
    },
    {
      id: "FO-20261215-002",
      kind: "bug",
      severity: "P1",
      status: "open",
      title: "Fix flaky test",
      visibility: "local_private",
    },
  ],
  counts: { total: 2, decisions: 1, bugs: 1, explicit: 0, implied: 0 },
  open_decisions_count: 1,
  overflow_alert: null,
};

const liveSandbox = {
  window: {
    location: { hash: "#overview", search: "", pathname: "/", href: "http://127.0.0.1:8765/#overview" },
    history: { replaceState() {} },
    localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
    matchMedia: () => ({ matches: false, addEventListener() {} }),
    __EOS_SNAPSHOT__: baseSnap,
    __EOS_RUNTIME__: {
      live_api: "/api/snapshot.json",
      writable: true,
      csrf_token: "csrf-v230",
      chains_status_api: "/api/chains/status",
      chains_control_api: "/api/chains/control",
      followons_api: "/api/followons",
      followons_add_api: "/api/followons/add",
      followons_resolve_api: "/api/followons/resolve",
      followons_promote_api: "/api/followons/promote",
    },
    __EOS_I18N_META__: localesMeta,
    __EOS_I18N_EN__: bundles.en,
    __EOS_I18N_BUNDLES__: bundles,
    addEventListener() {},
  },
  document: {
    body,
    documentElement: makeEl("html", { lang: "en-US", dir: "ltr" }),
    getElementById: (id) => byId.get(id) || null,
    createElement: (tag) => makeEl(tag),
    querySelector: (sel) => (sel === ".tabs-bar" ? tabsBar : sel === ".tabs" ? navTabs : sel === "main.main" ? mainEl : null),
    querySelectorAll: () => [],
    addEventListener() {},
  },
  fetch: async (url, opts = {}) => {
    fetchCalls.push({ url, opts });
    const hdrs = { get: () => "application/json" };
    const u = String(url);
    if (u.includes("/api/snapshot.json")) return { ok: true, status: 200, headers: hdrs, json: async () => baseSnap };
    if (u.includes("/api/chains/status")) return { ok: true, status: 200, headers: hdrs, json: async () => chainsPayload };
    if (u.includes("/api/followons/resolve")) {
      followonsPayload = { ok: true, items: [], counts: { total: 0, decisions: 0, bugs: 0, explicit: 0, implied: 0 }, open_decisions_count: 0 };
      chainsPayload = { ok: true, chains: [], summary: { total: 0, active: 0, halted_blocked: 0, awaiting_decision: 0, planned: 0 }, halted_count: 0 };
      return { ok: true, status: 200, headers: hdrs, json: async () => ({ ok: true }) };
    }
    if (u.includes("/api/followons/promote")) return { ok: true, status: 200, headers: hdrs, json: async () => ({ ok: true, card_ref: "EPIC_001/S1-01" }) };
    if (u.includes("/api/followons/add")) return { ok: true, status: 200, headers: hdrs, json: async () => ({ ok: true, followon: { id: "FO-NEW" } }) };
    if (u.includes("/api/followons")) return { ok: true, status: 200, headers: hdrs, json: async () => followonsPayload };
    if (u.includes("/api/chains/control")) return { ok: true, status: 200, headers: hdrs, json: async () => ({ ok: true }) };
    return { ok: true, status: 200, headers: hdrs, json: async () => ({ ok: true }) };
  },
  navigator: { languages: ["en-US"], language: "en-US" },
  localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
  history: { replaceState() {} },
  HTMLDialogElement: function() {},
  AbortController,
  ResizeObserver: class { observe() {} disconnect() {} },
  URL, Blob, URLSearchParams, Intl, Map, Set, Array, Object, Number, String, Boolean, Math, Date, RegExp, JSON, Promise, Error,
  setTimeout, clearTimeout, setInterval: () => 1, clearInterval: () => {}, requestAnimationFrame: () => 1, cancelAnimationFrame: () => {}, console,
  module: { exports: {} },
};
liveSandbox.HTMLDialogElement.prototype = { closedBy: "any" };
liveSandbox.globalThis = liveSandbox;
vm.runInNewContext(fs.readFileSync("framework/site_assets/app.js", "utf8"), liveSandbox);
const app = liveSandbox.module.exports;

(async () => {
  await new Promise((r) => setTimeout(r, 20));
  await app.fetchChainsStatus(true);
  await app.fetchFollowons(true);

  const effAtt = app.getEffectiveHumanAttentionState();
  assert.strictEqual(effAtt.openDecisionFollowons, 1);
  assert.strictEqual(effAtt.haltedBlockedChains, 1);
  assert.strictEqual(effAtt.unreadCount, 2);
  assert.strictEqual(byId.get("topInboxUnreadBadge").textContent, "2");
  assert.strictEqual(byId.get("topInboxUnreadBadge").hidden, false);

  app.renderOverview();
  const ovHtml = byId.get("panel-overview").innerHTML;
  assert(ovHtml.includes('id="overviewChainsFollowonsAlert"'));

  app.renderBoard();
  const boardHtml = byId.get("panel-board").innerHTML;
  assert(boardHtml.includes('id="boardChainsFollowonsPanel"'));
  assert(boardHtml.includes("wave-halted"));
  assert(
    boardHtml.includes('<span class="chain-stream-chip pill-danger"><span class="ltr-iso" dir="ltr">s1b</span> · <span class="ltr-iso" dir="ltr">codex</span> · Halted / Blocked</span>'),
    "blocked stream chip must render pill-danger with s1b, codex, and Halted / Blocked"
  );
  assert(boardHtml.includes("FO-20261215-001"));
  assert(boardHtml.includes('dir="ltr"'));
  assert(!boardHtml.includes("<img src=x"), "HTML in chain title must be escaped");
  assert(!boardHtml.includes("<script>alert(1)"), "HTML in followon title must be escaped");

  await app.submitChainControl("wave-planned", "approve", { expected_sha256: fullSha });
  const appCall = fetchCalls.find((c) => String(c.url).includes("/api/chains/control"));
  assert(appCall && appCall.opts.headers["X-SwarmCNS-CSRF"] === "csrf-v230");
  assert.strictEqual(JSON.parse(appCall.opts.body).expected_sha256, fullSha);

  await app.submitFollowonAdd({ kind: "explicit", severity: "P2", title: "New UI followon" });
  assert(fetchCalls.some((c) => String(c.url).includes("/api/followons/add")));

  await app.submitFollowonPromote("FO-20261215-002");
  assert(fetchCalls.some((c) => String(c.url).includes("/api/followons/promote")));

  await app.submitFollowonResolve("FO-20261215-001", "answer", { answer: "2 (Recommended)", record_decision: true });
  assert(fetchCalls.some((c) => String(c.url).includes("/api/followons/resolve")));

  app.renderOverview();
  const ovAfter = byId.get("panel-overview").innerHTML;
  assert(!ovAfter.includes("overviewChainsFollowonsAlert"), "Overview alert must disappear when 0 open decisions and 0 halted chains");
  console.log("CHAINS_FOLLOWONS_UI_DOM_OK");
})().catch((err) => { console.error(err); process.exit(1); });
'''
    proc = subprocess.run([node_bin, "-e", node_script], cwd=str(ROOT), capture_output=True, text=True)
    assert proc.returncode == 0, f"{proc.stdout}\n{proc.stderr}"
    assert "CHAINS_FOLLOWONS_UI_DOM_OK" in proc.stdout


def test_gate2_http_private_followon_decision_403_and_chains_status_strips_log_paths(
    tmp_path: Path,
) -> None:
    repo = _make_repo(tmp_path, "gate2_http_repo")
    # Seed a public chain state containing absolute host paths in stdout_log/stderr_log/followons_receipt_path
    m = _sample_manifest("host-scrub-chain")
    p = cns_chain.plan_chain(repo, m, save=True)
    cns_chain.approve_chain(repo, "host-scrub-chain", confirm_sha=p["manifest_sha256"])
    with cns_chain.chain_lock(repo):
        st = cns_chain._load_state_unlocked(repo, "host-scrub-chain")
        assert st is not None
        st["streams"]["s1-core"]["stdout_log"] = "/Users/fakehost/repo/.cns-local/chains/logs/s1.out.log"
        st["streams"]["s1-core"]["stderr_log"] = "/Users/fakehost/repo/.cns-local/chains/logs/s1.err.log"
        st["streams"]["s1-core"]["followons_receipt_path"] = "/Users/fakehost/repo/.cns-local/chains/receipts/s1.fo.json"
        cns_chain._save_state_unlocked(repo, "host-scrub-chain", st)

    # Seed a local_private decision follow-on referencing public epic EPIC_001_TST
    priv_fo = cns_followon.add_followon(
        repo,
        kind="decision",
        title="Private decision tied to public epic",
        source_epic="EPIC_001_TST",
        visibility="local_private",
    )["followon"]

    srv = cns_site.create_live_server(
        repo, host="127.0.0.1", port=0, writable=True, exclude_private=False, epic_mod=epic
    )
    try:
        # P2-1: /api/chains/status?exclude_private=1 strips stdout_log, stderr_log, followons_receipt_path
        st_code, payload = _dispatch(srv, "GET", "/api/chains/status?exclude_private=1")
        assert st_code == 200
        ch = next(c for c in payload["chains"] if c["chain_id"] == "host-scrub-chain")
        s1 = ch["streams"]["s1-core"]
        assert "stdout_log" not in s1
        assert "stderr_log" not in s1
        assert "followons_receipt_path" not in s1

        # P1-1: /api/followons/resolve with record_decision=True on private follow-on -> HTTP 403
        st_html, html_body = _dispatch(srv, "GET", "/")
        assert st_html == 200
        csrf = _extract_runtime(html_body)["csrf_token"]
        r_code, r_body = _dispatch(
            srv,
            "POST",
            "/api/followons/resolve",
            body_json={
                "followon_id": priv_fo["id"],
                "action": "answer",
                "answer": "SECRET_VAL",
                "record_decision": True,
            },
            headers={"X-SwarmCNS-CSRF": csrf},
        )
        assert r_code == 403
        assert r_body["error"] == "block_private_in_tracked_path"

        # P2-R2-1(a): promoting a local_private follow-on when no private stream exists raises
        # epic.CnsError -> HTTP 400 JSON (never drops the socket).
        p_code, p_body = _dispatch(
            srv,
            "POST",
            "/api/followons/promote",
            body_json={"followon_id": priv_fo["id"]},
            headers={"X-SwarmCNS-CSRF": csrf},
        )
        assert p_code == 400
        assert p_body["ok"] is False
        assert p_body["error"] == "followon_promote_failed"

        # P2-R2-1(b): unignored private stream epic raises cns_privacy.PrivacyPolicyError -> HTTP 403 JSON
        # on BOTH /api/followons/resolve (record_decision=True) and /api/followons/promote.
        (repo / ".cns" / "cns_local_streams.yaml").write_text(
            "streams:\n"
            "  - id: priv_unignored\n"
            "    title: Private Unignored\n"
            "    kind: epic_stream\n"
            "    category: inbox\n"
            "    visibility: local_private\n"
            "    path: internal/private/EPIC_901_PRV\n",
            encoding="utf-8",
        )
        epic.init_epic(
            repo / "internal" / "private" / "EPIC_901_PRV",
            "EPIC_901_PRV",
            "Unignored Private Epic",
            light=True,
        )
        r2_code, r2_body = _dispatch(
            srv,
            "POST",
            "/api/followons/resolve",
            body_json={
                "followon_id": priv_fo["id"],
                "action": "answer",
                "answer": "SECRET_VAL",
                "record_decision": True,
                "epic": "internal/private/EPIC_901_PRV",
            },
            headers={"X-SwarmCNS-CSRF": csrf},
        )
        assert r2_code == 403
        assert r2_body["ok"] is False

        p2_code, p2_body = _dispatch(
            srv,
            "POST",
            "/api/followons/promote",
            body_json={
                "followon_id": priv_fo["id"],
                "epic": "internal/private/EPIC_901_PRV",
            },
            headers={"X-SwarmCNS-CSRF": csrf},
        )
        assert p2_code == 403
        assert p2_body["ok"] is False
    finally:
        srv.server_close()
