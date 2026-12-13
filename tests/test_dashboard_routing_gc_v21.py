"""Tests for v2.1.0 Dashboard Multi-Stream Intake Routing, Shipped-Card GC (DOC-21),
and cns_extensions Dashboard tabs/routes integration (EPIC_044_RGC S2-01).
"""

from __future__ import annotations

import http.client
import io
import json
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

import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_extensions  # noqa: E402
import cns_gc  # noqa: E402
import cns_routing  # noqa: E402
import cns_site  # noqa: E402
import epic  # noqa: E402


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
    cns_extensions.clear_registered_extensions()
    yield
    cns_extensions.clear_registered_extensions()


def _git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True)
    return proc.stdout.strip()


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
    ctype = resp.getheader("Content-Type") or ""
    if "application/json" in ctype:
        return resp.status, json.loads(resp_body.decode("utf-8"))
    return resp.status, {"raw": resp_body.decode("utf-8", errors="replace")}


def _make_repo(tmp_path: Path, *, name: str = "repo", repo_id: str = "demo-repo") -> Path:
    repo = tmp_path / name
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
        "validate:\n  worktree_check: false\n"
        "streams:\n"
        "  - id: support\n"
        "    title: Support\n"
        "    kind: standing_stream\n"
        "    path: specs/SUPPORT\n"
        "  - id: notes\n"
        "    title: Private Notes\n"
        "    kind: standing_stream\n"
        "    private: true\n"
        "    path: .cns-local/notes\n",
        encoding="utf-8",
    )
    (repo / ".gitignore").write_text(".cns-local/\n.cns-site/\n", encoding="utf-8")
    (repo / "README.md").write_text(f"# {repo_id}\n", encoding="utf-8")
    (repo / "specs" / "SUPPORT").mkdir(parents=True, exist_ok=True)
    (repo / ".cns-local" / "notes").mkdir(parents=True, exist_ok=True)
    epic.init_epic(repo / "specs" / "EPIC_001_ALP", "EPIC_001_ALP", "Alpha Epic", light=True)
    _git(repo, "add", "README.md", ".gitignore", "cns/cns_repo_config.yaml", "specs")
    _git(repo, "commit", "-m", "init")
    return repo


def _create_shipped_drift(repo: Path) -> tuple[Path, Path]:
    """Create an unclosed completed epic (EPIC_002_SHP) and an open release-gate card."""
    ep_dir = repo / "specs" / "EPIC_002_SHP"
    epic.init_epic(ep_dir, "EPIC_002_SHP", "Shipped Feature", light=True)
    c_done = ep_dir / "_cns" / "work" / "S1-01.md"
    c_done.write_text(
        "---\n"
        "id: S1-01\n"
        "title: \"Build feature\"\n"
        "kind: task\n"
        "severity: P1\n"
        "stage: S1\n"
        "status: done\n"
        "depends_on: []\n"
        "created: \"2026-12-10\"\n"
        "updated: \"2026-12-10\"\n"
        "---\n\n# S1-01\n\n## History\n\n- 2026-12-10 — done\n",
        encoding="utf-8",
    )
    rel_card = ep_dir / "_cns" / "work" / "REL-01.md"
    rel_card.write_text(
        "---\n"
        "id: REL-01\n"
        "title: \"Release Gate v2.0.9\"\n"
        "kind: task\n"
        "stage: REL\n"
        "status: in_progress\n"
        "tags: [release-gate]\n"
        "target_version: \"v2.0.9\"\n"
        "depends_on: [S1-01]\n"
        "created: \"2026-12-10\"\n"
        "updated: \"2026-12-10\"\n"
        "---\n\n# REL-01\n\n## History\n\n- 2026-12-10 — in_progress\n",
        encoding="utf-8",
    )
    _git(repo, "add", "specs/EPIC_002_SHP")
    _git(repo, "commit", "-m", "add shipped epic with open release gate")
    _git(repo, "tag", "v2.0.9")
    return ep_dir, rel_card


# ---------------------------------------------------------------------------
# 1. GET /api/intake/routes (Sanitization, ?repo=, exclude_private)
# ---------------------------------------------------------------------------


def test_api_intake_routes_sanitized_repo_and_exclude_private(tmp_path: Path) -> None:
    repo1 = _make_repo(tmp_path, name="repo1", repo_id="alpha-repo")
    repo2 = _make_repo(tmp_path, name="repo2", repo_id="beta-repo")

    (repo1 / "cns" / "cns_routing.yaml").write_text(
        "version: 1\n"
        "default_stream: inbox\n"
        "classifier:\n"
        "  mode: reflex\n"
        "  confidence_threshold: 0.75\n"
        "  allow_llm_router: false\n"
        "routes:\n"
        "  - id: support-public\n"
        "    target_stream: support\n"
        "    target_stream_kind: non_code_stream\n"
        "    addresses:\n"
        "      - support@example.com\n"
        "    aliases:\n"
        "      - support-alias\n"
        "    mcp_routes:\n"
        "      - support-mcp\n"
        "    mcp_tokens:\n"
        "      - secret-raw-token-should-never-leak\n"
        "    sender_allowlist:\n"
        "      - vip@example.com\n"
        "    blocked_senders:\n"
        "      - spam@example.com\n"
        "    priority: 10\n"
        "    description: Route support mail\n",
        encoding="utf-8",
    )
    (repo1 / ".cns-local" / "cns_routing.yaml").write_text(
        "routes:\n"
        "  - id: private-notes-route\n"
        "    target_stream: notes\n"
        "    target_stream_kind: non_code_stream\n"
        "    addresses:\n"
        "      - founder-notes@example.com\n"
        "    priority: 5\n",
        encoding="utf-8",
    )
    (repo2 / "cns" / "cns_routing.yaml").write_text(
        "version: 1\n"
        "classifier:\n"
        '  mode: "off"\n'
        "  confidence_threshold: 0.90\n"
        "routes:\n"
        "  - id: beta-route\n"
        "    target_stream: support\n"
        "    addresses:\n"
        "      - beta@example.com\n",
        encoding="utf-8",
    )
    _git(repo1, "add", "cns/cns_routing.yaml")
    _git(repo1, "commit", "-m", "add shared routing")
    _git(repo2, "add", "cns/cns_routing.yaml")
    _git(repo2, "commit", "-m", "add beta routing")

    srv_full = cns_site.create_live_server(
        repo1,
        host="127.0.0.1",
        port=0,
        writable=False,
        exclude_private=False,
        repos=[repo1, repo2],
        epic_mod=epic,
    )
    try:
        st, body = _dispatch(srv_full, "GET", "/api/intake/routes")
        assert st == 200
        assert body["ok"] is True
        assert body["repo_id"] == "alpha-repo"
        assert body["exclude_private"] is False
        assert body["classifier"]["mode"] == "reflex"
        assert body["classifier"]["confidence_threshold"] == pytest.approx(0.75)
        assert body["quarantine_fallback"]["unmatched_target"] == "inbox"
        assert body["quarantine_fallback"]["executable_requires_human_promotion"] is True

        route_ids = [r["id"] for r in body["routes"]]
        assert "support-public" in route_ids
        assert "private-notes-route" in route_ids

        sup = next(r for r in body["routes"] if r["id"] == "support-public")
        assert sup["addresses"] == ["support@example.com"]
        assert sup["aliases"] == ["support-alias"]
        assert "support-mcp" in sup["mcp_routes"]
        assert sup["mcp_token_count"] == 1
        assert "mcp_tokens" not in sup
        assert "sender_allowlist" not in sup
        assert "blocked_senders" not in sup

        # Zero secret or machine-local path leakage
        dumped = json.dumps(body)
        assert "secret-raw-token-should-never-leak" not in dumped
        assert "vip@example.com" not in dumped
        assert str(tmp_path) not in dumped

        # Multi-repo ?repo=beta-repo
        st2, body2 = _dispatch(srv_full, "GET", "/api/intake/routes?repo=beta-repo")
        assert st2 == 200
        assert body2["repo_id"] == "beta-repo"
        assert [r["id"] for r in body2["routes"]] == ["beta-route"]
        assert body2["classifier"]["mode"] == "off"

        # Unknown ?repo= returns 404
        st_unk, body_unk = _dispatch(srv_full, "GET", "/api/intake/routes?repo=nope")
        assert st_unk == 404
        assert body_unk["error"] == "unknown_repo"
    finally:
        srv_full.server_close()

    srv_pub = cns_site.create_live_server(
        repo1,
        host="127.0.0.1",
        port=0,
        writable=False,
        exclude_private=True,
        epic_mod=epic,
    )
    try:
        st_p, body_p = _dispatch(srv_pub, "GET", "/api/intake/routes")
        assert st_p == 200
        assert body_p["exclude_private"] is True
        p_ids = [r["id"] for r in body_p["routes"]]
        assert "support-public" in p_ids
        assert "private-notes-route" not in p_ids
        assert "founder-notes@example.com" not in json.dumps(body_p)
        assert all(".cns-local" not in s for s in body_p["sources"])
    finally:
        srv_pub.server_close()


# ---------------------------------------------------------------------------
# 2. GET & POST /api/gc/shipped (Security Gates, Zero Deletions, Apply)
# ---------------------------------------------------------------------------


def test_api_gc_shipped_guards_dry_run_apply_and_zero_deletions(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, name="gc_repo", repo_id="gc-repo")
    ep_dir, rel_card = _create_shipped_drift(repo)
    files_before = sorted(p.relative_to(repo).as_posix() for p in repo.rglob("*") if ".git" not in p.parts)

    # 1. Read-only server allows GET dry-run scan, rejects POST with 405
    srv_ro = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=False, epic_mod=epic)
    try:
        st_get, body_get = _dispatch(srv_ro, "GET", "/api/gc/shipped")
        assert st_get == 200
        assert body_get["ok"] is True
        assert body_get["clean"] is False
        assert body_get["counts"]["total"] >= 1
        assert any(it["card_id"] == "REL-01" for it in body_get["items"])
        assert str(tmp_path) not in json.dumps(body_get)

        st_post_ro, body_post_ro = _dispatch(
            srv_ro,
            "POST",
            "/api/gc/shipped",
            body={"apply": True},
            headers={"X-SwarmCNS-CSRF": srv_ro.cns_csrf_token},
        )
        assert st_post_ro == 405
        assert body_post_ro["error"] == "read_only_server"
    finally:
        srv_ro.server_close()

    # 2. Writable server enforces Host, Origin, and CSRF before running GC
    srv_wr = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic)
    try:
        hdrs = {"X-SwarmCNS-CSRF": srv_wr.cns_csrf_token}

        st_host, _ = _dispatch(srv_wr, "POST", "/api/gc/shipped", body={"apply": True}, headers=hdrs, host="evil.example:8765")
        assert st_host == 403

        st_csrf, body_csrf = _dispatch(srv_wr, "POST", "/api/gc/shipped", body={"apply": True}, headers={"X-SwarmCNS-CSRF": "bad"})
        assert st_csrf == 403
        assert body_csrf["error"] == "invalid_csrf"

        st_orig, _ = _dispatch(
            srv_wr,
            "POST",
            "/api/gc/shipped",
            body={"apply": True},
            headers={**hdrs, "Origin": "http://evil.example:9999"},
        )
        assert st_orig == 403

        # Dry-run POST ({apply: false}) leaves card open
        st_dry, body_dry = _dispatch(srv_wr, "POST", "/api/gc/shipped", body={"apply": False}, headers=hdrs)
        assert st_dry == 200
        assert body_dry["mode"] == "dry_run"
        assert body_dry["deleted_files"] == []
        assert "status: in_progress" in rel_card.read_text(encoding="utf-8")

        # Apply POST ({apply: true}) closes REL-01 AND EPIC_002_SHP with ZERO deletions
        st_apply, body_apply = _dispatch(srv_wr, "POST", "/api/gc/shipped", body={"apply": True}, headers=hdrs)
        assert st_apply == 200
        assert body_apply["ok"] is True
        assert body_apply["mode"] == "apply"
        assert body_apply["deleted_files"] == []
        assert body_apply["applied_count"] >= 2
        assert body_apply["clean"] is True
        assert body_apply["counts"]["total"] == 0

        assert "status: done" in rel_card.read_text(encoding="utf-8")
        assert "status: complete" in (ep_dir / "_cns" / "EPIC.md").read_text(encoding="utf-8")

        files_after = sorted(p.relative_to(repo).as_posix() for p in repo.rglob("*") if ".git" not in p.parts)
        assert set(files_before).issubset(set(files_after)), "Shipped-Card GC must never delete files"
    finally:
        srv_wr.server_close()


# ---------------------------------------------------------------------------
# 3. cns_extensions Dashboard Tabs & Routes Hook Integration
# ---------------------------------------------------------------------------


def test_cns_extensions_dashboard_tabs_and_routes_zero_overhead_and_wired(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_repo(tmp_path, name="ext_repo", repo_id="ext-repo")
    (repo / "cns" / "cns_repo_config.yaml").write_text(
        (repo / "cns" / "cns_repo_config.yaml").read_text(encoding="utf-8")
        + "privacy:\n  repo_posture: local_only\n",
        encoding="utf-8",
    )

    cns_extensions.clear_registered_extensions()
    monkeypatch.setattr(cns_extensions, "_cached_entry_points", lambda refresh=False: ())

    # Zero-overhead fast path: no extensions installed
    _orig_discover = cns_extensions.discover_extensions

    def _boom(**kwargs: Any) -> Any:
        raise AssertionError("discover_extensions must not run when has_installed_extensions() is False")

    monkeypatch.setattr(cns_extensions, "discover_extensions", _boom)

    srv_empty = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic)
    try:
        st_s, body_s = _dispatch(srv_empty, "GET", "/api/settings")
        assert st_s == 200
        assert body_s["extension_tabs"] == []

        st_404, _ = _dispatch(srv_empty, "GET", "/api/ext/demo/ping")
        assert st_404 == 404
        st_405, _ = _dispatch(
            srv_empty,
            "POST",
            "/api/ext/demo/act",
            body={"x": 1},
            headers={"X-SwarmCNS-CSRF": srv_empty.cns_csrf_token},
        )
        assert st_405 == 405
    finally:
        srv_empty.server_close()

    # Now register a trusted programmatic extension with Dashboard tab + GET/POST routes
    monkeypatch.setattr(cns_extensions, "discover_extensions", _orig_discover)
    monkeypatch.setattr(cns_extensions, "_cached_entry_points", lambda refresh=False: ())

    class DemoDashboardExt:
        name = "demo_dash"
        version = "1.0.0"
        api_version = "1.0"

        def register_dashboard_tabs(self) -> list[dict[str, Any]]:
            return [{"id": "demo-panel", "label": "Demo Panel", "order": 50}]

        def register_dashboard_routes(self) -> list[dict[str, Any]]:
            return [
                {
                    "method": "GET",
                    "path": "/api/ext/demo/ping",
                    "handler": lambda ctx: {"ok": True, "repo_id": ctx["repo_id"], "ping": "pong"},
                },
                {
                    "method": "POST",
                    "path": "/api/ext/demo/echo",
                    "handler": lambda ctx: {"ok": True, "echo": ctx["body"].get("msg", "")},
                },
            ]

    try:
        cns_extensions.register_extension(DemoDashboardExt(), source="programmatic")

        srv_ro = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=False, epic_mod=epic)
        try:
            st_set, body_set = _dispatch(srv_ro, "GET", "/api/settings")
            assert st_set == 200
            assert len(body_set["extension_tabs"]) == 1
            assert body_set["extension_tabs"][0]["id"] == "demo-panel"
            assert body_set["extension_tabs"][0]["label"] == "Demo Panel"

            st_snap, body_snap = _dispatch(srv_ro, "GET", "/api/snapshot.json")
            assert st_snap == 200
            assert len(body_snap["meta"]["extension_tabs"]) == 1

            st_ping, body_ping = _dispatch(srv_ro, "GET", "/api/ext/demo/ping")
            assert st_ping == 200
            assert body_ping["ok"] is True
            assert body_ping["ping"] == "pong"
            assert body_ping["extension"] == "demo_dash"

            # Read-only server rejects extension POST
            st_ext_ro, body_ext_ro = _dispatch(
                srv_ro,
                "POST",
                "/api/ext/demo/echo",
                body={"msg": "hi"},
                headers={"X-SwarmCNS-CSRF": srv_ro.cns_csrf_token},
            )
            assert st_ext_ro == 405
            assert body_ext_ro["error"] == "read_only_server"
        finally:
            srv_ro.server_close()

        srv_wr = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic)
        try:
            # Missing CSRF on extension POST -> 403
            st_no_csrf, _ = _dispatch(srv_wr, "POST", "/api/ext/demo/echo", body={"msg": "hi"})
            assert st_no_csrf == 403

            st_ok, body_ok = _dispatch(
                srv_wr,
                "POST",
                "/api/ext/demo/echo",
                body={"msg": "hello-ext"},
                headers={"X-SwarmCNS-CSRF": srv_wr.cns_csrf_token},
            )
            assert st_ok == 200
            assert body_ok["ok"] is True
            assert body_ok["echo"] == "hello-ext"
        finally:
            srv_wr.server_close()
    finally:
        cns_extensions.clear_registered_extensions()


# ---------------------------------------------------------------------------
# 4. Node DOM Sandbox UI Tests (14-locale + RTL + Routing & GC Settings)
# ---------------------------------------------------------------------------


def test_node_settings_ui_intake_routing_and_shipped_gc_rtl() -> None:
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node binary not installed in test environment")

    node_script = r"""
const fs = require("fs");
const vm = require("vm");
const assert = require("assert");

const localesMeta = JSON.parse(fs.readFileSync("framework/site_assets/i18n/locales.json", "utf8"));
const enCatalog = JSON.parse(fs.readFileSync("framework/site_assets/i18n/en.json", "utf8"));
const arCatalog = JSON.parse(fs.readFileSync("framework/site_assets/i18n/ar.json", "utf8"));
const bundles = {};
for (const m of localesMeta) {
  bundles[m.code] = JSON.parse(fs.readFileSync(`framework/site_assets/i18n/${m.code}.json`, "utf8"));
}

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
  const listeners = {};
  const el = {
    tagName: String(tag).toUpperCase(),
    id: props.id || "",
    className: props.className || "",
    hidden: Boolean(props.hidden),
    disabled: false,
    open: false,
    value: "",
    checked: false,
    textContent: "",
    title: "",
    placeholder: "",
    children: [],
    attrs: {},
    dataset: props.dataset || {},
    style: {},
    get firstChild() { return this.children[0] || null; },
    get innerHTML() { return htmlBuf; },
    set innerHTML(val) {
      htmlBuf = String(val == null ? "" : val);
      const idMatches = htmlBuf.matchAll(/\bid="([^"]+)"/g);
      for (const m of idMatches) {
        if (!byId.has(m[1])) makeEl("div", { id: m[1] });
      }
    },
    setAttribute(k, v) {
      this.attrs[k] = String(v);
      if (k === "id") { this.id = String(v); byId.set(this.id, this); }
      if (k === "lang") this.lang = String(v);
      if (k === "dir") this.dir = String(v);
    },
    getAttribute(k) {
      if (k === "dir" && this.dir) return this.dir;
      return k in this.attrs ? this.attrs[k] : null;
    },
    appendChild(c) { c.parentNode = this; this.children.push(c); if (c.id) byId.set(c.id, c); return c; },
    removeChild(c) {
      this.children = this.children.filter((x) => x !== c);
      const dropIds = (node) => {
        if (node && node.id && byId.get(node.id) === node) byId.delete(node.id);
        (node && node.children || []).forEach(dropIds);
      };
      dropIds(c);
    },
    remove() { if (this.id) byId.delete(this.id); },
    addEventListener(ev, fn) { (listeners[ev] = listeners[ev] || []).push(fn); },
    dispatchEvent(ev) { for (const fn of (listeners[ev.type] || [])) fn(ev); },
    click() { this.dispatchEvent({ type: "click" }); },
    showModal() { this.open = true; },
    close() { this.open = false; },
    focus() {},
    closest() { return null; },
    querySelectorAll() { return []; },
    querySelector(sel) {
      if (typeof sel === "string" && sel.startsWith("#")) return byId.get(sel.slice(1)) || null;
      if (sel === ".toast-close-btn") return makeEl("button");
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
]) {
  makeEl(id.includes("Dialog") ? "dialog" : "div", { id });
}

const snap = {
  meta: { repo_id: "demo-repo", repo_name: "Demo Repo", counts: {} },
  streams: [{ id: "support", title: "Support", kind: "standing_stream", stream_kind: "standing_stream", color: "#0284c7" }],
  epics: [],
  items: [],
  decisions: [],
  owner_inbox: [],
  dag: { nodes: [], edges: [] },
  knowledge: { nodes: [], edges: [] },
  audit: { stale_evidence: [], awaiting_owner: [], overdue_ledger: [], parse_errors: [] },
};

const csrfTok = "csrf-demo-token-123";
const requests = [];
const routesPayload = {
  ok: true,
  repo_id: "demo-repo",
  exclude_private: false,
  default_stream: "inbox",
  sources: ["cns/cns_routing.yaml"],
  routes: [
    {
      id: "support-mail",
      target_stream: "support",
      target_stream_kind: "non_code_stream",
      addresses: ["support@example.com"],
      aliases: ["help@example.com"],
      mcp_routes: ["support-mcp"],
      catch_all: false,
      priority: 10,
      description: "Customer support intake",
    },
  ],
  classifier: {
    mode: "reflex",
    confidence_threshold: 0.75,
    allow_llm_router: false,
    reflex_rule_count: 4,
  },
};
const gcDryPayload = {
  ok: true,
  clean: false,
  epics_scanned: 2,
  cards_scanned: 5,
  git_tags_count: 1,
  counts: { completed_epics_still_active: 1, release_gate_cards_open: 1, linked_shipped_cards_open: 0, total: 2 },
  items: [
    {
      kind: "release_gate_card_open",
      epic_id: "EPIC_002_SHP",
      card_id: "REL-01",
      current_status: "in_progress",
      target_status: "done",
      reason: "Release-gate card EPIC_002_SHP/REL-01 is still in_progress.",
    },
    {
      kind: "completed_epic_active",
      epic_id: "EPIC_002_SHP",
      card_id: null,
      current_status: "active",
      target_status: "complete",
      reason: "Epic EPIC_002_SHP has all cards closed.",
    },
  ],
};
const gcAppliedPayload = {
  ok: true,
  clean: true,
  mode: "apply",
  applied_count: 2,
  deleted_files: [],
  epics_scanned: 2,
  cards_scanned: 5,
  git_tags_count: 1,
  counts: { completed_epics_still_active: 0, release_gate_cards_open: 0, linked_shipped_cards_open: 0, total: 0 },
  items: [],
  snapshot: snap,
};

const sandbox = {
  window: {
    innerWidth: 1280,
    location: { hash: "#overview", search: "", pathname: "/", href: "http://127.0.0.1:8765/" },
    history: { replaceState() {} },
    localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
    matchMedia: () => ({ matches: false, addEventListener() {} }),
    addEventListener() {},
    __EOS_SNAPSHOT__: snap,
    __EOS_LIVE_API__: "/api/snapshot.json",
    __EOS_RUNTIME__: {
      live_api: "/api/snapshot.json",
      writable: true,
      csrf_token: csrfTok,
      settings_api: "/api/settings",
      streams_settings_api: "/api/streams/settings",
      intake_routes_api: "/api/intake/routes",
      gc_shipped_api: "/api/gc/shipped",
      gc_shipped_apply_api: "/api/gc/shipped",
    },
    __EOS_I18N_META__: localesMeta,
    __EOS_I18N_EN__: enCatalog,
    __EOS_I18N_BUNDLES__: bundles,
  },
  document: {
    body,
    documentElement: root,
    title: "",
    hidden: false,
    activeElement: body,
    getElementById: (id) => byId.get(id) || null,
    createElement: (tag) => makeEl(tag),
    querySelector: () => null,
    querySelectorAll: () => [],
    addEventListener() {},
  },
  navigator: { languages: ["en-US"] },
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
  fetch: async (url, init = {}) => {
    const method = (init && init.method) || "GET";
    const hdrs = (init && init.headers) || {};
    const bodyObj = init && init.body ? JSON.parse(init.body) : null;
    requests.push({ method, url, hdrs, bodyObj });
    if (url === "/api/settings") {
      return { ok: true, status: 200, headers: { get: () => null }, json: async () => ({ provider: "local", model: "local-rules", providers: [{ id: "local", label: "Local", requires_key: false }] }) };
    }
    if (url === "/api/streams/settings") {
      return { ok: true, status: 200, headers: { get: () => null }, json: async () => ({ ok: true, streams: [] }) };
    }
    if (url === "/api/intake/routes" && method === "GET") {
      return { ok: true, status: 200, headers: { get: () => null }, json: async () => routesPayload };
    }
    if (url === "/api/gc/shipped" && method === "GET") {
      return { ok: true, status: 200, headers: { get: () => null }, json: async () => gcDryPayload };
    }
    if (url === "/api/gc/shipped" && method === "POST") {
      assert.strictEqual(hdrs["X-SwarmCNS-CSRF"], csrfTok);
      assert.strictEqual(bodyObj.apply, true);
      return { ok: true, status: 200, headers: { get: () => null }, json: async () => gcAppliedPayload };
    }
    throw new Error("Unexpected fetch: " + method + " " + url);
  },
  module: { exports: {} },
};
sandbox.HTMLDialogElement.prototype = { closedBy: "any" };
sandbox.globalThis = sandbox;
vm.runInNewContext(fs.readFileSync("framework/site_assets/app.js", "utf8"), sandbox);
const app = sandbox.module.exports;

const walkAll = (node, out = []) => {
  out.push(node);
  (node.children || []).forEach((c) => walkAll(c, out));
  return out;
};

(async () => {
  await app.__EOS_I18N_API__.setLocale("ar");
  await app.openSettingsModal();
  assert.strictEqual(root.dir, "rtl");

  // Both GET endpoints fetched once on Settings open
  assert.strictEqual(requests.filter((r) => r.url === "/api/intake/routes" && r.method === "GET").length, 1);
  assert.strictEqual(requests.filter((r) => r.url === "/api/gc/shipped" && r.method === "GET").length, 1);

  // Intake routing section rendered with localized Arabic copy + LTR-isolated CLI commands/addresses
  const intakeCard = byId.get("intakeRoutingSettingsCard");
  assert(intakeCard, "Intake routing card must be mounted");
  const intakeNodes = walkAll(intakeCard);
  const hasSupportAddr = intakeNodes.some((n) => n.textContent === "support@example.com" && n.getAttribute("dir") === "ltr");
  assert(hasSupportAddr, "Route address must be LTR-isolated in RTL mode");
  const hasCliCmd = intakeNodes.some((n) => n.textContent === "cns intake routes" && n.getAttribute("dir") === "ltr");
  assert(hasCliCmd, "CLI command must be LTR-isolated in RTL mode");
  assert(byId.get("intakeRoutingQuarantineNote").textContent === arCatalog["settings.intake_routing_quarantine_note"]);

  // Shipped-Card GC section rendered with drift count and apply button
  const gcCard = byId.get("shippedGcSettingsCard");
  assert(gcCard, "Shipped GC card must be mounted");
  assert(byId.get("shippedGcPreviewList").children.length === 2);
  const applyBtn = byId.get("shippedGcApplyBtn");
  assert(applyBtn && applyBtn.disabled === false);
  assert.strictEqual(applyBtn.textContent, arCatalog["settings.gc_shipped_apply_btn"]);

  // Click Close Shipped Items -> POST /api/gc/shipped with CSRF & {apply: true}
  applyBtn.click();
  await new Promise((r) => setTimeout(r, 25));
  assert.strictEqual(requests.filter((r) => r.url === "/api/gc/shipped" && r.method === "POST").length, 1);
  assert(byId.get("shippedGcCleanMsg"), "Clean message should appear after closing shipped items");
  assert.strictEqual(byId.get("shippedGcCountBadge").textContent, arCatalog["settings.gc_shipped_clean_badge"]);

  // Read-only mode hides #shippedGcApplyBtn and renders read-only hint
  sandbox.window.__EOS_RUNTIME__.writable = false;
  sandbox.window.__EOS_RUNTIME__.gc_shipped_apply_api = null;
  await app.openSettingsModal();
  const roNodes = walkAll(byId.get("shippedGcSettingsCard"));
  assert.strictEqual(roNodes.some((n) => n.id === "shippedGcApplyBtn"), false);
  const roText = roNodes.map((n) => n.textContent).join(" ");
  assert(roText.includes(arCatalog["settings.gc_shipped_readonly_hint"]), "Read-only hint must show when writable=false");

  console.log("NODE_ROUTING_GC_UI_OK");
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
"""
    proc = subprocess.run(
        [node_bin, "-"],
        input=node_script,
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, f"Node failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    assert "NODE_ROUTING_GC_UI_OK" in proc.stdout


def test_registration_banner_global_persistence_and_settings_api(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Dismissing the registration banner persists globally across repos and upgrades without clobbering AI settings."""
    import cns_chat_store

    global_settings = tmp_path / "home_cns" / "settings.json"
    monkeypatch.setenv("CNS_GLOBAL_SETTINGS_PATH", str(global_settings))
    monkeypatch.delenv("CNS_CHAT_PROVIDER", raising=False)

    repo_a = _make_repo(tmp_path, name="repo_a", repo_id="reg-repo-a")
    repo_b = _make_repo(tmp_path, name="repo_b", repo_id="reg-repo-b")

    # Defaults to False before dismissal
    init_cfg = cns_chat_store.load_settings(repo_a)
    assert init_cfg["registration_banner_dismissed"] is False

    # Configure an AI provider globally first
    cns_chat_store.save_settings(
        repo_a,
        {
            "provider": "openrouter",
            "model": "anthropic/claude-sonnet-4",
            "base_url": "https://openrouter.ai/api/v1",
            "api_key_env": "OPENROUTER_API_KEY",
        },
        scope="global",
    )

    # Dismissing banner via partial global update preserves AI provider/model settings
    after_dismiss = cns_chat_store.save_settings(
        repo_a,
        {"registration_banner_dismissed": True},
        scope="global",
    )
    assert after_dismiss["registration_banner_dismissed"] is True
    assert after_dismiss["provider"] == "openrouter"
    assert after_dismiss["model"] == "anthropic/claude-sonnet-4"

    # Survives across a completely different repo (and simulated upgrades where ~/.cns/settings.json stays intact)
    assert cns_chat_store.load_settings(repo_b)["registration_banner_dismissed"] is True

    # Updating AI provider later globally does NOT reset registration_banner_dismissed
    after_provider_change = cns_chat_store.save_settings(repo_a, {"provider": "ollama"}, scope="global")
    assert after_provider_change["provider"] == "ollama"
    assert after_provider_change["registration_banner_dismissed"] is True

    # Adding a per-repo AI override does NOT clobber global registration_banner_dismissed
    after_repo_override = cns_chat_store.save_settings(
        repo_a,
        {"provider": "local"},
        scope="repo",
    )
    assert after_repo_override["provider"] == "local"
    assert after_repo_override["registration_banner_dismissed"] is True

    # Dashboard HTTP API round-trip: POST /api/settings persists & render_html reflects it
    cns_chat_store.save_settings(repo_a, {"registration_banner_dismissed": False}, scope="global")
    srv = cns_site.create_live_server(repo_a, host="127.0.0.1", port=0, writable=True, epic_mod=epic)
    try:
        st_get, body_get = _dispatch(srv, "GET", "/api/settings")
        assert st_get == 200
        assert body_get["registration_banner_dismissed"] is False

        # Missing CSRF rejected
        st_nocsrf, _ = _dispatch(
            srv,
            "POST",
            "/api/settings",
            body={"scope": "global", "registration_banner_dismissed": True},
        )
        assert st_nocsrf == 403

        # Valid CSRF persists dismissal
        st_post, body_post = _dispatch(
            srv,
            "POST",
            "/api/settings",
            headers={"X-SwarmCNS-CSRF": srv.cns_csrf_token},
            body={"scope": "global", "registration_banner_dismissed": True},
        )
        assert st_post == 200
        assert body_post["ok"] is True
        assert body_post["settings"]["registration_banner_dismissed"] is True

        # Live rendered HTML embeds registration_banner_dismissed=true and updates_portal_url
        st_html, body_html = _dispatch(srv, "GET", "/")
        assert st_html == 200
        html_live = body_html["raw"]
        assert '"registration_banner_dismissed": true' in html_live
        assert '"updates_portal_url": "https://updates.swarmcns.ai"' in html_live
        assert 'id="registrationBanner"' in html_live
    finally:
        srv.server_close()

    # Read-only server blocks POST /api/settings (405)
    srv_ro = cns_site.create_live_server(repo_a, host="127.0.0.1", port=0, writable=False, epic_mod=epic)
    try:
        st_ro, _ = _dispatch(
            srv_ro,
            "POST",
            "/api/settings",
            headers={"X-SwarmCNS-CSRF": srv_ro.cns_csrf_token},
            body={"scope": "global", "registration_banner_dismissed": False},
        )
        assert st_ro == 405
    finally:
        srv_ro.server_close()


def test_registration_banner_ui_14_locales_and_dismiss_behavior() -> None:
    """Verify registration.* keys exist across all 14 locales and app.js wires banner + Settings card."""
    i18n_dir = ROOT / "framework" / "site_assets" / "i18n"
    locales = [e["code"] for e in json.loads((i18n_dir / "locales.json").read_text(encoding="utf-8"))]
    expected_keys = {
        "registration.banner_title",
        "registration.banner_body",
        "registration.banner_cta",
        "registration.banner_dismiss",
        "registration.banner_dismiss_aria",
        "registration.settings_title",
        "registration.settings_desc",
        "registration.settings_register_btn",
        "registration.settings_feed_btn",
        "registration.settings_hide_banner_label",
        "registration.settings_saved",
    }
    en_cat = json.loads((i18n_dir / "en.json").read_text(encoding="utf-8"))
    for k in expected_keys:
        assert k in en_cat and en_cat[k].strip(), f"Missing en key {k}"
    for code in locales:
        cat = json.loads((i18n_dir / f"{code}.json").read_text(encoding="utf-8"))
        for k in expected_keys:
            assert k in cat and isinstance(cat[k], str) and cat[k].strip(), f"Missing {code}:{k}"
            if code != "en":
                assert cat[k] != en_cat[k], f"Untranslated key {code}:{k}"

    app_js = (ROOT / "framework" / "site_assets" / "app.js").read_text(encoding="utf-8")
    assert "registrationBannerDismissBtn" in app_js
    assert "registrationUpdatesSettingsCard" in app_js
    assert "settingsRegistrationBannerHideChk" in app_js
    assert "https://updates.swarmcns.ai" in app_js
    assert "/feed.atom" in app_js

