"""Tests for EOS v1.5.0 Dashboard UX Upgrades:
1. Local upgrade/reload banners + default-OFF opt-in upstream release check (/api/check-updates, /api/state)
2. Live Progress Map UX fixes (no fake cyan pulsing, held/awaiting exclusion, Live Swarm first, Latest #, Jump to Now)
3. Overview 'Active Epics Progress & Remaining Tasks' panel + clickable open cards + +N more toggle
4. Gantt Timeline fixes (local TZ axis ticks, real execution_started_at/execution_finished_at, multi-epic labels, held bars)
5. 14-language RTL localization parity
"""

from __future__ import annotations

import http.client
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import urllib.error
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = ROOT / "framework"
SCRIPTS = ROOT / "scripts"
ASSETS_DIR = FRAMEWORK / "site_assets"
I18N_DIR = ASSETS_DIR / "i18n"

for _p in (str(FRAMEWORK), str(SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cns_board  # noqa: E402
import cns_config  # noqa: E402
import cns_site  # noqa: E402
import epic as epic_mod  # noqa: E402
import install as install_mod  # noqa: E402
import streams  # noqa: E402

_USER_SITE = str(Path(yaml.__file__).resolve().parent.parent)


@pytest.fixture(autouse=True)
def _isolate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake_home = tmp_path / "isolated_home"
    fake_home.mkdir(parents=True, exist_ok=True)
    orig_pp = os.environ.get("PYTHONPATH", "")
    extra_paths = [p for p in (_USER_SITE, site_packages_dir()) if p]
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


def site_packages_dir() -> str:
    import site

    return site.getusersitepackages()


def _git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True)
    return proc.stdout.strip()


def _dispatch(
    server: Any,
    method: str,
    path: str,
    *,
    body_json: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    host: str | None = None,
) -> tuple[int, Any]:
    port = server.server_address[1]
    req_hdrs = {"Host": host if host is not None else f"127.0.0.1:{port}"}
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
    req_bytes = ("\r\n".join(req_lines) + "\r\n").encode("utf-8") + body_bytes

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


def _extract_csrf_from_html(html_text: str) -> str:
    import re

    m = re.search(r'"csrf_token"\s*:\s*"([0-9a-f]+)"', html_text)
    assert m, "csrf_token missing from rendered dashboard HTML"
    return m.group(1)


def _init_sample_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "ux_repo"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Tester")
    _git(repo, "config", "user.email", "tester@example.com")
    install_mod.install(repo, modules=[], with_starter=False)

    (repo / "cns" / "cns_repo_config.yaml").write_text(
        "repo_id: ux-repo\n"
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

    ep_dir = repo / "specs" / "EPIC_001_TST"
    epic_mod.init_epic(ep_dir, "EPIC_001_TST", "UX Test Epic", light=False)
    (ep_dir / "_cns" / "work" / "S1-01.md").write_text(
        "---\n"
        "id: S1-01\n"
        'title: "Executed wave card"\n'
        "stage: S1\n"
        "status: done\n"
        'created: "2026-12-08"\n'
        'updated: "2026-12-08 23:40 ET"\n'
        "---\n\n"
        "## Acceptance\n\n- [x] Done\n\n"
        "## History\n\n"
        "- 2026-12-08 — created\n"
        "- 2026-12-08 23:10 ET — claimed by worker-1\n"
        "- 2026-12-08 23:35 ET — verified → done\n",
        encoding="utf-8",
    )
    (ep_dir / "_cns" / "work" / "S1-02.md").write_text(
        "---\n"
        "id: S1-02\n"
        'title: "Unclaimed ready card"\n'
        "stage: S1\n"
        "status: todo\n"
        'created: "2026-12-08"\n'
        'updated: "2026-12-08"\n'
        "---\n\n## History\n\n- 2026-12-08 — created\n",
        encoding="utf-8",
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "init")
    return repo


def _run_node(script: str, *, env_extra: dict[str, str] | None = None) -> str:
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node binary not installed in test environment")
    env = dict(os.environ)
    if env_extra:
        env.update(env_extra)
    proc = subprocess.run(
        [node_bin, "-"],
        input=script,
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, f"Node exited {proc.returncode}:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    return proc.stdout


# ---------------------------------------------------------------------------
# 1. Server Version Status & Static/Public Export Exclusion
# ---------------------------------------------------------------------------


def test_server_version_status_detection_and_export_exclusion(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = _init_sample_repo(tmp_path)
    fake_ver = tmp_path / "cns_version.py"
    fake_js = tmp_path / "app.js"
    fake_ver.write_text('CNS_VERSION = "1.4.0"\n', encoding="utf-8")
    fake_js.write_text("// boot\n", encoding="utf-8")

    monkeypatch.setattr(cns_site, "CNS_VERSION_PATH", fake_ver)
    monkeypatch.setattr(cns_site, "APP_JS_PATH", fake_js)

    srv = cns_site.create_live_server(repo, port=0, writable=False, epic_mod=epic_mod)
    try:
        st, state_data = _dispatch(srv, "GET", "/api/state")
        assert st == 200
        assert state_data["ok"] is True
        svs = state_data["server_version_status"]
        assert svs["boot_version"] == "1.4.0"
        assert svs["disk_version"] == "1.4.0"
        assert svs["server_restart_required"] is False
        assert svs["assets_changed"] is False
        assert isinstance(svs.get("restart_command"), str)
        assert "site serve" in svs["restart_command"]
        assert str(repo.resolve()) in svs["restart_command"]

        # Upgrade cns_version.py on disk -> server_restart_required flips True
        fake_ver.write_text('CNS_VERSION = "1.5.0"\n', encoding="utf-8")
        fake_js.write_text("// upgraded asset\n", encoding="utf-8")
        st2, snap_data = _dispatch(srv, "GET", "/api/snapshot.json")
        assert st2 == 200
        svs2 = snap_data["server_version_status"]
        assert svs2["boot_version"] == "1.4.0"
        assert svs2["disk_version"] == "1.5.0"
        assert svs2["server_restart_required"] is True
        assert svs2["assets_changed"] is True

        st3, health_data = _dispatch(srv, "GET", "/api/health")
        assert st3 == 200
        assert health_data["server_version_status"]["server_restart_required"] is True
    finally:
        srv.server_close()

    # Static and public exports MUST NEVER contain server_version_status
    static_out = tmp_path / "static_site"
    built = cns_site.build_site(repo, static_out, epic_mod=epic_mod)
    assert "server_version_status" not in built["snapshot"]
    snap_json = json.loads((static_out / "snapshot.json").read_text(encoding="utf-8"))
    assert "server_version_status" not in snap_json

    pub_out = tmp_path / "public_site"
    pub = cns_site.export_public_progress(repo, pub_out, epic_mod=epic_mod)
    assert "server_version_status" not in pub["payload"]


# ---------------------------------------------------------------------------
# 2. Execution Timestamp Enrichment (No Fake Midnight Bricks)
# ---------------------------------------------------------------------------


def test_snapshot_enriches_execution_started_and_finished_timestamps(tmp_path: Path) -> None:
    repo = _init_sample_repo(tmp_path)
    snap = cns_site.site_snapshot(repo, epic_mod=epic_mod, lite=True)
    by_id = {it["id"]: it for it in snap["items"] if it.get("item_kind") == "card"}

    # S1-01 was created 2026-12-08, claimed at 23:10 ET (04:10Z Dec 9), done at 23:35 ET (04:35Z Dec 9)
    assert by_id["S1-01"]["execution_started_at"] == "2026-12-09T04:10:00Z"
    assert by_id["S1-01"]["execution_finished_at"] == "2026-12-09T04:35:00Z"

    # Unclaimed card S1-02 falls back to declared_updated_at / updated_at / created_at
    assert by_id["S1-02"]["execution_started_at"] != ""
    assert by_id["S1-02"]["execution_finished_at"] == ""

    pm_by_id = {n["id"]: n for n in snap["progress_map"]["nodes"]}
    assert pm_by_id["S1-01"]["execution_started_at"] == "2026-12-09T04:10:00Z"
    assert pm_by_id["S1-01"]["execution_finished_at"] == "2026-12-09T04:35:00Z"


# ---------------------------------------------------------------------------
# 3. POST /api/check-updates Security, Caching, SemVer & Offline Fallback
# ---------------------------------------------------------------------------


def test_post_check_updates_gates_caching_semver_and_offline(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = _init_sample_repo(tmp_path)

    # Read-only server must reject POST /api/check-updates with 405
    srv_ro = cns_site.create_live_server(repo, port=0, writable=False, epic_mod=epic_mod)
    try:
        st_html, html_ro = _dispatch(srv_ro, "GET", "/")
        assert st_html == 200
        csrf_ro = _extract_csrf_from_html(html_ro)
        st_ro, err_ro = _dispatch(
            srv_ro,
            "POST",
            "/api/check-updates",
            body_json={"force": True},
            headers={"X-SwarmCNS-CSRF": csrf_ro},
        )
        assert st_ro == 405
        assert err_ro["error"] == "read_only_server"
    finally:
        srv_ro.server_close()

    # Writable server: test CSRF + fixed URL + mocked SemVer + 0o600 cache + force + offline
    srv_rw = cns_site.create_live_server(repo, port=0, writable=True, epic_mod=epic_mod)
    try:
        st_html, html_rw = _dispatch(srv_rw, "GET", "/")
        assert st_html == 200
        csrf_rw = _extract_csrf_from_html(html_rw)

        # Missing CSRF -> 403
        st_bad_csrf, err_csrf = _dispatch(
            srv_rw, "POST", "/api/check-updates", body_json={"force": False}
        )
        assert st_bad_csrf == 403
        assert err_csrf["error"] == "invalid_csrf"

        calls: list[str] = []

        class _FakeResp:
            def __init__(self, payload: dict[str, Any]) -> None:
                self._data = json.dumps(payload).encode("utf-8")

            def read(self, _n: int = -1) -> bytes:
                return self._data

            def __enter__(self) -> "_FakeResp":
                return self

            def __exit__(self, *args: Any) -> None:
                return None

        def _mock_urlopen_newer(req: Any, timeout: float = 5) -> _FakeResp:
            calls.append(req.full_url)
            assert timeout == 5
            return _FakeResp({
                "tag_name": "v99.2.0",
                "name": "EOS v99.2.0",
                "html_url": "https://github.com/swarmcns/swarmcns/releases/tag/v99.2.0",
                "published_at": "2026-12-09T00:00:00Z",
            })

        monkeypatch.setattr(cns_site.urllib.request, "urlopen", _mock_urlopen_newer)

        # Pass an evil URL param in body -> MUST be ignored; calls ONLY UPSTREAM_LATEST_RELEASE_URL
        st1, res1 = _dispatch(
            srv_rw,
            "POST",
            "/api/check-updates",
            body_json={"url": "http://169.254.169.254/latest", "force": False},
            headers={"X-SwarmCNS-CSRF": csrf_rw},
        )
        assert st1 == 200
        assert res1["ok"] is True
        assert res1["update_available"] is True
        assert res1["latest_version"] == "99.2.0"
        assert res1["cached"] is False
        assert calls == [cns_site.UPSTREAM_LATEST_RELEASE_URL]

        cache_file = repo / ".cns-local" / "update_check_cache.json"
        assert cache_file.is_file()
        assert stat.S_IMODE(cache_file.stat().st_mode) == 0o600

        # Second call without force uses 24h cache (urlopen not called again)
        st2, res2 = _dispatch(
            srv_rw,
            "POST",
            "/api/check-updates",
            body_json={"force": False},
            headers={"X-SwarmCNS-CSRF": csrf_rw},
        )
        assert st2 == 200
        assert res2["ok"] is True
        assert res2["cached"] is True
        assert res2["update_available"] is True
        assert len(calls) == 1

        # force=True refreshes via urlopen; test up-to-date SemVer
        def _mock_urlopen_same(req: Any, timeout: float = 5) -> _FakeResp:
            calls.append(req.full_url)
            return _FakeResp({
                "tag_name": "v1.0.0",
                "html_url": "https://github.com/swarmcns/swarmcns/releases/tag/v1.0.0",
            })

        monkeypatch.setattr(cns_site.urllib.request, "urlopen", _mock_urlopen_same)
        st3, res3 = _dispatch(
            srv_rw,
            "POST",
            "/api/check-updates",
            body_json={"force": True},
            headers={"X-SwarmCNS-CSRF": csrf_rw},
        )
        assert st3 == 200
        assert res3["ok"] is True
        assert res3["cached"] is False
        assert res3["update_available"] is False
        assert len(calls) == 2

        # Offline / DNS failure -> clean offline fallback
        def _mock_urlopen_offline(req: Any, timeout: float = 5) -> Any:
            raise urllib.error.URLError("DNS offline")

        monkeypatch.setattr(cns_site.urllib.request, "urlopen", _mock_urlopen_offline)
        st4, res4 = _dispatch(
            srv_rw,
            "POST",
            "/api/check-updates",
            body_json={"force": True},
            headers={"X-SwarmCNS-CSRF": csrf_rw},
        )
        assert st4 == 200
        assert res4["ok"] is False
        assert res4["offline"] is True
        assert res4["update_available"] is False
    finally:
        srv_rw.server_close()


# ---------------------------------------------------------------------------
# 4. Node/JS Unit Tests: Agent Claim Liveness, Subway/Grid, Jump to Now,
#    Latest #, Overview Active Epics Progress, Upgrade UX, and Gantt Fixes
# ---------------------------------------------------------------------------


def test_js_live_swarm_no_fake_pulse_jump_to_now_latest_and_overview_panel() -> None:
    script = r'''
const fs = require("fs");
const vm = require("vm");
const assert = require("assert");

const sandbox = {
  window: {
    __EOS_I18N_EN__: JSON.parse(fs.readFileSync("framework/site_assets/i18n/en.json", "utf8")),
    __EOS_I18N_META__: JSON.parse(fs.readFileSync("framework/site_assets/i18n/locales.json", "utf8")),
  },
  Intl,
  URLSearchParams,
  URL,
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
  Error,
  module: { exports: {} },
};
sandbox.globalThis = sandbox;
vm.runInNewContext(fs.readFileSync("framework/site_assets/app.js", "utf8"), sandbox);
const app = sandbox.module.exports;

const {
  isCardActivelyExecutingByAgent,
  collectLiveSwarmContext,
  pickLatestActiveEpicId,
  pickLatestEpicId,
  pickJumpToNowTarget,
  buildProgressMapData,
  buildSubwayMapSvgString,
  buildCompletionGridSvgString,
  buildActiveEpicsProgressModel,
  renderActiveEpicsProgressPanelHtml,
  isUpstreamUpdateOptIn,
} = app;

// 0. Opt-in update checker defaults OFF and init() makes zero automatic update requests
assert.strictEqual(isUpstreamUpdateOptIn(), false);
const appSrc = fs.readFileSync("framework/site_assets/app.js", "utf8");
const initStart = appSrc.indexOf("function init()");
const initEnd = appSrc.indexOf("function _makeSafeEl(", initStart);
const initBody = appSrc.slice(initStart, initEnd);
assert(!initBody.includes("checkUpstreamUpdates"), "init() must NEVER auto-check upstream updates on page load");

const nowMs = Date.parse("2026-12-09T05:00:00Z");

// 1. isCardActivelyExecutingByAgent rules
const snap = {
  board: {
    reclaim_config: { idle_timeout_minutes: 60 },
    presence: [
      { agent: "g2-dashboard-ux", epic: "EPIC_024_WKT", card: "S1-01", tool: "antigravity", is_active: true },
      { agent: "idle-worker", epic: "EPIC_025_TOP", card: "", tool: "antigravity", is_active: true },
    ],
  },
  epics: [
    { id: "EPIC_010_DONE", epic_num: 10, title: "Done Epic", health: "complete", updated_at: "2026-12-01T10:00:00Z", status_summary: { total: 1, done: 1 } },
    { id: "EPIC_020_HUMAN", epic_num: 20, title: "Human Stream", health: "active", updated_at: "2026-12-08T10:00:00Z", status_summary: { total: 2, in_progress: 1, todo: 1 } },
    { id: "EPIC_024_WKT", epic_num: 24, title: "Worktree Swarm", health: "active", updated_at: "2026-12-09T04:55:00Z", status_summary: { total: 3, done: 1, in_progress: 1, ready: 1 } },
    { id: "EPIC_025_TOP", epic_num: 25, title: "Top Swarm", health: "active", updated_at: "2026-12-09T04:58:00Z", status_summary: { total: 8, done: 1, todo: 7 } },
    { id: "EPIC_026_AUT", epic_num: 26, title: "Deferred Future Epic", health: "deferred", updated_at: "2026-12-09T04:59:00Z", status_summary: { total: 1, deferred: 1 } },
  ],
  items: [
    { uid: "EPIC_010_DONE/S1-01", id: "S1-01", epic_id: "EPIC_010_DONE", epic_num: 10, item_kind: "card", stage: "S1", title: "Finished", status: "done", effective_status: "done", updated_at: "2026-12-01T10:00:00Z" },
    { uid: "EPIC_020_HUMAN/STR-01", id: "STR-01", epic_id: "EPIC_020_HUMAN", epic_num: 20, item_kind: "card", stage: "S1", title: "Human task", status: "in_progress", effective_status: "claimed", claimed: true, claimed_by: "owner", owner: "owner", updated_at: "2026-12-08T10:00:00Z" },
    { uid: "EPIC_020_HUMAN/HLD-01", id: "HLD-01", epic_id: "EPIC_020_HUMAN", epic_num: 20, item_kind: "card", stage: "S1", title: "Held task", status: "in_progress", effective_status: "claimed", claimed: true, hold: true, claimed_by: "worker-held", updated_at: "2026-12-09T04:50:00Z" },
    { uid: "EPIC_020_HUMAN/AWT-01", id: "AWT-01", epic_id: "EPIC_020_HUMAN", epic_num: 20, item_kind: "card", stage: "S1", title: "Awaiting owner", status: "in_progress", effective_status: "claimed", claimed: true, awaiting: "Owner", claimed_by: "worker-wait", updated_at: "2026-12-09T04:50:00Z" },
    { uid: "EPIC_024_WKT/S1-00", id: "S1-00", epic_id: "EPIC_024_WKT", epic_num: 24, item_kind: "card", stage: "S1", title: "Done WKT", status: "done", effective_status: "done", updated_at: "2026-12-09T04:00:00Z" },
    { uid: "EPIC_024_WKT/S1-01", id: "S1-01", epic_id: "EPIC_024_WKT", epic_num: 24, item_kind: "card", stage: "S1", title: "Active Agent Card", status: "in_progress", effective_status: "claimed", claimed: true, claimed_by: "g2-dashboard-ux", updated_at: "2026-12-09T04:55:00Z" },
    { uid: "EPIC_024_WKT/S2-01", id: "S2-01", epic_id: "EPIC_024_WKT", epic_num: 24, item_kind: "card", stage: "S2", title: "Ready Frontier", status: "todo", effective_status: "ready", priority: 1, updated_at: "2026-12-09T04:50:00Z" },
    { uid: "EPIC_025_TOP/S1-01", id: "S1-01", epic_id: "EPIC_025_TOP", epic_num: 25, item_kind: "card", stage: "S1", title: "Done Top", status: "done", effective_status: "done", updated_at: "2026-12-09T04:10:00Z" },
    { uid: "EPIC_025_TOP/S1-02", id: "S1-02", epic_id: "EPIC_025_TOP", epic_num: 25, item_kind: "card", stage: "S1", title: "Frontier Top 1", status: "todo", effective_status: "ready", priority: 1, updated_at: "2026-12-09T04:58:00Z" },
    { uid: "EPIC_025_TOP/S1-03", id: "S1-03", epic_id: "EPIC_025_TOP", epic_num: 25, item_kind: "card", stage: "S1", title: "Frontier Top 2", status: "todo", effective_status: "todo", priority: 2 },
    { uid: "EPIC_025_TOP/S1-04", id: "S1-04", epic_id: "EPIC_025_TOP", epic_num: 25, item_kind: "card", stage: "S1", title: "Open 4", status: "todo", effective_status: "todo", priority: 3 },
    { uid: "EPIC_025_TOP/S1-05", id: "S1-05", epic_id: "EPIC_025_TOP", epic_num: 25, item_kind: "card", stage: "S1", title: "Open 5", status: "todo", effective_status: "todo", priority: 4 },
    { uid: "EPIC_025_TOP/S1-06", id: "S1-06", epic_id: "EPIC_025_TOP", epic_num: 25, item_kind: "card", stage: "S1", title: "Open 6", status: "todo", effective_status: "todo", priority: 5 },
    { uid: "EPIC_025_TOP/S1-07", id: "S1-07", epic_id: "EPIC_025_TOP", epic_num: 25, item_kind: "card", stage: "S1", title: "Open 7", status: "blocked", effective_status: "blocked", priority: 6 },
    { uid: "EPIC_025_TOP/S1-08", id: "S1-08", epic_id: "EPIC_025_TOP", epic_num: 25, item_kind: "card", stage: "S1", title: "Open 8", status: "todo", effective_status: "todo", priority: 7 },
    { uid: "EPIC_026_AUT/S1-01", id: "S1-01", epic_id: "EPIC_026_AUT", epic_num: 26, item_kind: "card", stage: "S1", title: "Deferred item", status: "deferred", effective_status: "deferred", updated_at: "2026-12-09T04:59:00Z" },
  ],
};

const byUid = Object.fromEntries(snap.items.map((c) => [c.uid, c]));
assert.strictEqual(isCardActivelyExecutingByAgent(byUid["EPIC_024_WKT/S1-01"], { snapshot: snap, nowMs }), true, "Live presence agent card must be active");
assert.strictEqual(isCardActivelyExecutingByAgent(byUid["EPIC_020_HUMAN/STR-01"], { snapshot: snap, nowMs }), false, "Human owner card must NOT pulse as active agent");
assert.strictEqual(isCardActivelyExecutingByAgent(byUid["EPIC_020_HUMAN/HLD-01"], { snapshot: snap, nowMs }), false, "Held card must NOT be active agent");
assert.strictEqual(isCardActivelyExecutingByAgent(byUid["EPIC_020_HUMAN/AWT-01"], { snapshot: snap, nowMs }), false, "Awaiting card must NOT be active agent");
assert.strictEqual(
  isCardActivelyExecutingByAgent({
    uid: "E/X-1", id: "X-1", epic_id: "E", status: "in_progress", claimed_by: "nova@example.com", updated_at: "2026-12-09T04:55:00Z"
  }, { snapshot: { board: { presence: [] } }, nowMs }),
  false,
  "Email human handle must NOT count as active agent"
);
assert.strictEqual(
  isCardActivelyExecutingByAgent({
    uid: "E/X-2", id: "X-2", epic_id: "E", status: "in_progress", claimed_by: "agent-worker", claimed_session_id: "sess-1", updated_at: "2026-12-09T04:55:00Z"
  }, { snapshot: { board: { presence: [] } }, nowMs }),
  true,
  "Recent non-human claimed_session_id agent card counts as active"
);
assert.strictEqual(
  isCardActivelyExecutingByAgent({
    uid: "E/X-3", id: "X-3", epic_id: "E", status: "in_progress", claimed_by: "stale-worker", updated_at: "2026-12-01T00:00:00Z"
  }, { snapshot: { board: { presence: [] } }, nowMs }),
  false,
  "Stale unverified claim must NOT count as active"
);

// 2. Linked worktree with bound_card: null (swarm-*) still surfaces active worker count
const wtData = {
  worktrees: [
    { path: "/repo", is_primary: true, merge_status: "primary" },
    { path: "/wt/swarm-1", display_path: "swarm-g2-dashboard", branch: "swarm-g2-dashboard", provider: "antigravity", merge_status: "unmerged", bound_card: null },
  ],
};
const swarmCtx = collectLiveSwarmContext({ board: { presence: [] }, epics: snap.epics, items: snap.items }, wtData, { nowMs });
assert.strictEqual(swarmCtx.activeWorkerCount, 1, "Unbound Antigravity swarm-* linked worktree must surface activeWorkerCount=1");

// 3. Subway Map & Completion Grid: pulse ONLY on live agent card, never on held/awaiting/human; Live Swarm badge present
const pm = buildProgressMapData(snap);
const subwaySvg = buildSubwayMapSvgString(pm.nodes, pm.edges, { epics: snap.epics, snapshot: snap, nowMs });
const gridSvg = buildCompletionGridSvgString(pm.nodes, snap.epics, { snapshot: snap, nowMs });

for (const [label, svg, pulseCls] of [["Subway", subwaySvg, "pm-live-halo"], ["Grid", gridSvg, "pm-live-tile"]]) {
  const pulseMatches = svg.match(new RegExp(pulseCls, "g")) || [];
  assert.strictEqual(pulseMatches.length, 1, `${label} must pulse ONLY 1 live agent card, got ${pulseMatches.length}`);
  const activeChunkStart = svg.indexOf('data-pm-uid="EPIC_024_WKT/S1-01"');
  const activeChunk = svg.slice(activeChunkStart, svg.indexOf("</g>", activeChunkStart));
  assert(activeChunk.includes(pulseCls), `${label} live agent card must have ${pulseCls}`);

  for (const calmUid of ["EPIC_020_HUMAN/STR-01", "EPIC_020_HUMAN/HLD-01", "EPIC_020_HUMAN/AWT-01"]) {
    const start = svg.indexOf(`data-pm-uid="${calmUid}"`);
    assert(start !== -1, `${calmUid} missing in ${label}`);
    const chunk = svg.slice(start, svg.indexOf("</g>", start));
    assert(!chunk.includes(pulseCls), `${label} calm/held/human card ${calmUid} must NOT pulse`);
  }
  assert(svg.includes('data-pm-live-swarm-badge="true"'), `${label} must show Live Swarm badge`);
  // Live-swarm epics (EPIC_024_WKT, EPIC_025_TOP) must sort before idle/human EPIC_020_HUMAN
  assert(svg.indexOf('data-pm-epic="EPIC_024_WKT"') < svg.indexOf('data-pm-epic="EPIC_020_HUMAN"'));
  assert(svg.indexOf('data-pm-epic="EPIC_025_TOP"') < svg.indexOf('data-pm-epic="EPIC_020_HUMAN"'));
}

// 4. 'Latest #' skips deferred EPIC_026_AUT and picks most recently active non-deferred epic
const latestPick = pickLatestActiveEpicId(pm.nodes, snap.epics, { requireCards: true, snapshot: snap, nowMs });
assert.notStrictEqual(latestPick, "EPIC_026_AUT", "Latest # must skip deferred EPIC_026_AUT");
assert.strictEqual(pickLatestEpicId(pm.nodes, snap.epics, { requireCards: true, snapshot: snap, nowMs }), latestPick);

// 5. 'Jump to Now' 3-tier priority
const j1 = pickJumpToNowTarget(pm.nodes, snap.epics, { snapshot: snap, nowMs });
assert.strictEqual(j1.tier, 1);
assert.strictEqual(j1.card.uid, "EPIC_024_WKT/S1-01", "Tier 1 must jump to live agent card");

// Remove live agent claim -> Tier 2 must jump to ready frontier on active swarm epic, NOT idle human STR-01!
const snapTier2 = JSON.parse(JSON.stringify(snap));
snapTier2.board.presence = [{ agent: "idle-worker", epic: "EPIC_025_TOP", card: "", tool: "antigravity", is_active: true }];
snapTier2.items = snapTier2.items.map((c) => c.uid === "EPIC_024_WKT/S1-01" ? { ...c, status: "done", effective_status: "done", claimed: false } : c);
const j2 = pickJumpToNowTarget(buildProgressMapData(snapTier2).nodes, snapTier2.epics, { snapshot: snapTier2, nowMs });
assert.strictEqual(j2.tier, 2);
assert.strictEqual(j2.card.uid, "EPIC_025_TOP/S1-02", "Tier 2 must jump to ready frontier on active swarm epic");

// Only idle human in_progress card remains -> Tier 3 fallback
const snapTier3 = {
  board: { presence: [] },
  epics: [snap.epics[1]],
  items: [byUid["EPIC_020_HUMAN/STR-01"]],
};
const j3 = pickJumpToNowTarget(buildProgressMapData(snapTier3).nodes, snapTier3.epics, { snapshot: snapTier3, nowMs });
assert.strictEqual(j3.tier, 3);
assert.strictEqual(j3.card.uid, "EPIC_020_HUMAN/STR-01");

// 6. Overview 'Active Epics Progress & Remaining Tasks' panel
const model = buildActiveEpicsProgressModel(snap, { worktreesData: wtData, nowMs });
const epicIds = model.epics.map((e) => e.id);
assert(!epicIds.includes("EPIC_010_DONE"), "Completed epic must be excluded");
assert(!epicIds.includes("EPIC_026_AUT"), "Deferred-only epic must be excluded");
assert(epicIds[0] === "EPIC_024_WKT" || epicIds[0] === "EPIC_025_TOP", "Live swarm epics sort first");
assert.strictEqual(epicIds[epicIds.length - 1], "EPIC_020_HUMAN", "Human idle epic sorts after live swarm epics");

const panelHtml = renderActiveEpicsProgressPanelHtml(snap, { worktreesData: wtData, nowMs });
assert(panelHtml.includes("Active Epics Progress &amp; Remaining Tasks"));
assert(panelHtml.includes("Live Swarm"));
assert(panelHtml.includes("1/3 done (33%) · 2 remaining"));
assert(panelHtml.includes('data-open-item="EPIC_024_WKT/S1-01"'));
assert(panelHtml.includes("@g2-dashboard-ux"));
assert(panelHtml.includes("Paused (On Hold)"));
assert(panelHtml.includes("Ready"));
assert(panelHtml.includes('data-toggle-epic-cards="EPIC_025_TOP"'), "EPIC_025_TOP has 7 open cards -> must render +N more toggle");
assert(panelHtml.includes("+1 more"));
assert(!panelHtml.includes('data-open-item="EPIC_025_TOP/S1-08"'), "7th open card hidden before expanding");

const expandedHtml = renderActiveEpicsProgressPanelHtml(snap, {
  worktreesData: wtData,
  nowMs,
  expandedEpics: { EPIC_025_TOP: true },
});
assert(expandedHtml.includes('data-open-item="EPIC_025_TOP/S1-08"'), "7th open card visible after expanding");
assert(expandedHtml.includes("Show less"));

console.log("JS_DASHBOARD_UX_OK");
'''
    out = _run_node(script)
    assert "JS_DASHBOARD_UX_OK" in out


def test_gantt_local_tz_real_timestamps_multi_epic_and_held_bars() -> None:
    gantt_script = r'''
const assert = require("assert");
const app = require("./framework/site_assets/app.js");

const { formatGanttAxisLabel, buildGanttTimelineSvgString } = app;

// 1. Local TZ formatting check (12-09T05:00:00Z in America/New_York is 12-09 00:00, NOT 05:00 UTC)
const ts = Date.parse("2026-12-09T05:00:00Z");
const expectedLocal = (() => {
  const d = new Date(ts);
  const p = (n) => String(n).padStart(2, "0");
  return `${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
})();
assert.strictEqual(formatGanttAxisLabel(ts, 6 * 3600 * 1000), expectedLocal);

// 2. Real execution_started_at / execution_finished_at prevents midnight bricks + multi-epic grouping + held amber bar
const nowMs = Date.parse("2026-12-09T05:00:00Z");
const nodes = [
  {
    uid: "EPIC_024_WKT/S2-01",
    id: "S2-01",
    epic_id: "EPIC_024_WKT",
    epic_num: 24,
    stage: "S2",
    title: "Wave 2 Dependent",
    status: "done",
    effective_status: "done",
    created_at: "2026-12-08",
    execution_started_at: "2026-12-09T04:30:00Z",
    execution_finished_at: "2026-12-09T04:50:00Z",
  },
  {
    uid: "EPIC_024_WKT/S1-01",
    id: "S1-01",
    epic_id: "EPIC_024_WKT",
    epic_num: 24,
    stage: "S1",
    title: "Wave 1 Prereq",
    status: "done",
    effective_status: "done",
    created_at: "2026-12-08",
    execution_started_at: "2026-12-09T04:00:00Z",
    execution_finished_at: "2026-12-09T04:25:00Z",
  },
  {
    uid: "EPIC_025_TOP/S1-01",
    id: "S1-01",
    epic_id: "EPIC_025_TOP",
    epic_num: 25,
    stage: "S1",
    title: "Live Executing",
    status: "in_progress",
    effective_status: "claimed",
    claimed: true,
    claimed_by: "worker-1",
    claimed_session_id: "sess-99",
    execution_started_at: "2026-12-09T04:40:00Z",
    updated_at: "2026-12-09T04:55:00Z",
  },
  {
    uid: "EPIC_025_TOP/S2-01",
    id: "S2-01",
    epic_id: "EPIC_025_TOP",
    epic_num: 25,
    stage: "S2",
    title: "Paused Held Task",
    status: "in_progress",
    effective_status: "held",
    hold: true,
    claimed_by: "worker-held",
    execution_started_at: "2026-12-09T04:15:00Z",
    updated_at: "2026-12-09T04:20:00Z",
  },
];
const edges = [
  { from: "EPIC_024_WKT/S2-01", to: "EPIC_024_WKT/S1-01", rel: "depends_on", cross_epic: false },
];

const svg = buildGanttTimelineSvgString(nodes, edges, { nowMs });

// Multi-epic labels include epic_id · card_id with LTR isolation
assert(svg.includes("EPIC_024_WKT · S1-01"));
assert(svg.includes("EPIC_024_WKT · S2-01"));
assert(svg.includes("EPIC_025_TOP · S1-01"));
assert(svg.includes('direction="ltr"'));

// Stage S1 sorts before S2 inside EPIC_024_WKT, and S1-01 bar starts strictly left of S2-01 bar (no backward brick!)
const s1Idx = svg.indexOf('data-pm-uid="EPIC_024_WKT/S1-01"');
const s2Idx = svg.indexOf('data-pm-uid="EPIC_024_WKT/S2-01"');
assert(s1Idx < s2Idx, "S1-01 must appear before S2-01 in Gantt");

const s1BarMatch = svg.slice(s1Idx).match(/<rect[^>]*x="([0-9.]+)"[^>]*width="([0-9.]+)"/);
const s2BarMatch = svg.slice(s2Idx).match(/<rect[^>]*x="([0-9.]+)"[^>]*width="([0-9.]+)"/);
assert(s1BarMatch && s2BarMatch);
const s1End = parseFloat(s1BarMatch[1]) + parseFloat(s1BarMatch[2]);
const s2Start = parseFloat(s2BarMatch[1]);
assert(parseFloat(s1BarMatch[1]) < s2Start, "Real execution_started_at keeps S1-01 strictly before S2-01");
assert(s1End <= s2Start + 1.0, "S1-01 (04:00-04:25) must finish before S2-01 (04:30-04:50)");

// Held card uses calm amber .pm-gantt-held and NO .pm-gantt-inflight / .pm-live-halo
const heldIdx = svg.indexOf('data-pm-uid="EPIC_025_TOP/S2-01"');
const heldChunk = svg.slice(heldIdx, svg.indexOf("</g>", heldIdx));
assert(heldChunk.includes("pm-gantt-held"), "Held card must render with calm amber .pm-gantt-held");
assert(!heldChunk.includes("pm-gantt-inflight"), "Held card must NOT render .pm-gantt-inflight");
assert(!heldChunk.includes("pm-live-halo"), "Held card must NOT render cyan .pm-live-halo");

// Live card uses .pm-gantt-inflight and .pm-live-halo
const liveIdx = svg.indexOf('data-pm-uid="EPIC_025_TOP/S1-01"');
const liveChunk = svg.slice(liveIdx, svg.indexOf("</g>", liveIdx));
assert(liveChunk.includes("pm-gantt-inflight"));
assert(liveChunk.includes("pm-live-halo"));

console.log("GANTT_UX_OK");
'''
    out_ny = _run_node(gantt_script, env_extra={"TZ": "America/New_York"})
    assert "GANTT_UX_OK" in out_ny
    out_utc = _run_node(gantt_script, env_extra={"TZ": "UTC"})
    assert "GANTT_UX_OK" in out_utc


def test_js_upgrade_banners_and_14_locale_rtl_parity() -> None:
    banner_script = r'''
const fs = require("fs");
const vm = require("vm");
const assert = require("assert");

function makeEl(tag, id) {
  const el = {
    tagName: String(tag || "div").toUpperCase(),
    id: id || "",
    className: "",
    textContent: "",
    value: "",
    options: [],
    selectedIndex: 0,
    open: false,
    hidden: true,
    children: [],
    dataset: {},
    attributes: {},
    style: {},
    listeners: {},
    close: () => {},
    showModal: () => {},
    focus: () => {},
    remove: () => {},
    closest: () => null,
    matches: () => false,
    scrollIntoView: () => {},
    insertAdjacentElement: () => {},
    querySelector: () => null,
    querySelectorAll: () => [],
    classList: {
      add: () => {},
      remove: () => {},
      toggle: () => {},
      contains: () => false,
    },
    setAttribute(k, v) { this.attributes[k] = String(v); },
    getAttribute(k) { return this.attributes[k] || null; },
    removeAttribute(k) { delete this.attributes[k]; },
    appendChild(child) { this.children.push(child); return child; },
    removeChild(child) {
      const idx = this.children.indexOf(child);
      if (idx >= 0) this.children.splice(idx, 1);
      return child;
    },
    addEventListener(ev, fn) { (this.listeners[ev] = this.listeners[ev] || []).push(fn); },
    get firstChild() { return this.children[0] || null; },
  };
  return el;
}

const byId = {
  serverRestartBanner: makeEl("div", "serverRestartBanner"),
  serverRestartBannerTitle: makeEl("strong", "serverRestartBannerTitle"),
  serverRestartBannerBody: makeEl("span", "serverRestartBannerBody"),
  serverReloadBtn: makeEl("button", "serverReloadBtn"),
  serverUpgradeBanner: makeEl("div", "serverUpgradeBanner"),
  upstreamReleaseBanner: makeEl("div", "upstreamReleaseBanner"),
};

const storage = new Map();
const sandbox = {
  window: {
    __EOS_SNAPSHOT__: { meta: { cns_version: "1.4.0" }, epics: [], items: [], streams: [], decisions: [], audit: {} },
    __EOS_RUNTIME__: { cns_version: "1.4.0", writable: true, check_updates_api: "/api/check-updates" },
    __EOS_I18N_EN__: JSON.parse(fs.readFileSync("framework/site_assets/i18n/en.json", "utf8")),
    __EOS_I18N_META__: JSON.parse(fs.readFileSync("framework/site_assets/i18n/locales.json", "utf8")),
    location: { port: "8765", hash: "", search: "", reload: () => {} },
    history: { replaceState: () => {} },
    addEventListener: () => {},
  },
  document: {
    documentElement: { lang: "en-US", dir: "ltr", setAttribute: () => {} },
    getElementById: (id) => byId[id] || (byId[id] = makeEl("div", id)),
    createElement: (tag) => makeEl(tag),
    createTextNode: (txt) => ({ nodeType: 3, textContent: String(txt || "") }),
    querySelector: () => null,
    querySelectorAll: () => [],
    addEventListener: () => {},
  },
  localStorage: {
    getItem: (k) => (storage.has(k) ? storage.get(k) : null),
    setItem: (k, v) => storage.set(k, String(v)),
  },
  HTMLDialogElement: { prototype: {} },
  navigator: { language: "en-US", clipboard: { writeText: async () => {} } },
  history: { replaceState: () => {} },
  setInterval: () => 0,
  clearInterval: () => {},
  setTimeout: () => 0,
  clearTimeout: () => {},
  fetch: async () => ({ ok: false, status: 404, json: async () => ({}) }),
  AbortController: class { constructor() { this.signal = {}; } abort() {} },
  Intl,
  URLSearchParams,
  URL,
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
  Error,
  module: { exports: {} },
};
sandbox.globalThis = sandbox;
sandbox.window.document = sandbox.document;
vm.runInNewContext(fs.readFileSync("framework/site_assets/app.js", "utf8"), sandbox);
const app = sandbox.module.exports;

// 1. server_restart_required renders #serverUpgradeBanner with 1-click Copy Restart Command
app.handleServerVersionPayload({
  cns_version: "1.4.0",
  server_version_status: {
    boot_version: "1.4.0",
    disk_version: "1.5.0",
    server_restart_required: true,
    assets_changed: true,
  },
});
assert.strictEqual(byId.serverUpgradeBanner.hidden, false);
const flatUpgradeText = JSON.stringify(byId.serverUpgradeBanner);
assert(flatUpgradeText.includes("Local SwarmCNS upgraded on disk"));
assert(flatUpgradeText.includes("Copy Restart Command"));
assert(flatUpgradeText.includes("site serve --writable --port 8765"));

// 2. Server restarted to newer cns_version -> #serverRestartBanner prompts Reload Tab
app.handleServerVersionPayload({
  cns_version: "1.5.0",
  server_version_status: {
    boot_version: "1.5.0",
    disk_version: "1.5.0",
    server_restart_required: false,
    assets_changed: false,
  },
});
assert.strictEqual(byId.serverUpgradeBanner.hidden, true);
assert.strictEqual(byId.serverRestartBanner.hidden, false);
assert.strictEqual(byId.serverReloadBtn.textContent, "Reload Tab");
assert(byId.serverRestartBannerTitle.textContent.includes("1.5.0"));

// 3. Upstream release banner renders link + Copy Upgrade Command
app.renderUpstreamReleaseBanner({
  ok: true,
  update_available: true,
  current_version: "1.4.0",
  latest_version: "1.5.0",
  tag_name: "v1.5.0",
  release_url: "https://github.com/swarmcns/swarmcns/releases/tag/v1.5.0",
});
assert.strictEqual(byId.upstreamReleaseBanner.hidden, false);
const flatUpstream = JSON.stringify(byId.upstreamReleaseBanner);
assert(flatUpstream.includes("SwarmCNS v1.5.0 available"));
assert(flatUpstream.includes("Release Notes"));
assert(flatUpstream.includes("Copy Upgrade Command"));

// 4. Opt-in toggle persists in localStorage
assert.strictEqual(app.isUpstreamUpdateOptIn(), false);
app.setUpstreamUpdateOptIn(true);
assert.strictEqual(app.isUpstreamUpdateOptIn(), true);
assert.strictEqual(storage.get("eos-check-updates-opt-in"), "1");

console.log("BANNERS_DOM_OK");
'''
    out = _run_node(banner_script)
    assert "BANNERS_DOM_OK" in out

    # Verify CSS RTL support for new classes and 14-locale parity
    css_text = (ASSETS_DIR / "styles.css").read_text(encoding="utf-8")
    assert '[dir="rtl"] .epic-progress-card' in css_text
    assert '[dir="rtl"] .epic-open-card-row' in css_text
    assert ".banner-cmd-code" in css_text
    assert "direction: ltr;" in css_text

    en_cat = json.loads((I18N_DIR / "en.json").read_text(encoding="utf-8"))
    for code in ("es", "fr", "de", "pt", "ja", "zh", "zh-TW", "ar", "ko", "hi", "it", "nl", "he"):
        cat = json.loads((I18N_DIR / f"{code}.json").read_text(encoding="utf-8"))
        assert set(cat.keys()) == set(en_cat.keys())
        assert cat["overview.live_swarm_badge"].strip() != ""
        assert cat["upgrade.banner_title"].strip() != ""
        assert cat["settings.updates_title"].strip() != ""



def test_agent_color_mode_display_agent_resolution_and_gantt_labels(tmp_path: Path) -> None:
    """Addendum 7: Agent color-mode resolves completed_by / History / owner across Subway, Grid, Gantt, and Legend."""
    repo = _init_sample_repo(tmp_path)
    cards_dir = repo / "specs" / "EPIC_001_TST" / "_cns" / "work"

    # Card A: done with completed_by (and agent: null)
    card_a = cards_dir / "S2-01.md"
    card_a.write_text(
        """---
id: S2-01
title: "Completed by UI Worker"
stage: S2
lane: ui
gate: G2
status: done
agent: null
completed_by: w2-dashboard-ui
owner: owner
started: "2026-12-09 00:10"
completed: "2026-12-09 03:10"
created: "2026-12-08"
updated: "2026-12-09"
---

## Goal
Ship UI improvements.

## History
- 2026-12-09 00:10 ET — claimed by earlier-bot.
- 2026-12-09 03:10 ET — status in_progress → done.
""",
        encoding="utf-8",
    )

    # Card B: done with agent: null and no completed_by, resolved from History (skipping trailing none)
    card_b = cards_dir / "S2-02.md"
    card_b.write_text(
        """---
id: S2-02
title: "History Released Worker"
stage: S2
lane: core
gate: G2
status: done
agent: null
owner: owner
started: "2026-12-09 00:20"
completed: "2026-12-09 02:50"
created: "2026-12-08"
updated: "2026-12-09"
---

## Goal
History attribution fallback.

## History
- 2026-12-09 00:20 ET — status todo → in_progress; claimed by starter-bot.
- 2026-12-09 01:30 ET — [rewound by verifier-x]
- 2026-12-09 02:50 ET — released cleanly (w1-worktree); cleared agent none.
""",
        encoding="utf-8",
    )

    # Card C: done with owner fallback only
    card_c = cards_dir / "S2-03.md"
    card_c.write_text(
        """---
id: S2-03
title: "Owner Fallback Card"
stage: S2
lane: core
gate: G2
status: done
agent: null
owner: alice-owner
started: "2026-12-09 01:00"
completed: "2026-12-09 03:30"
created: "2026-12-08"
updated: "2026-12-09"
---

## Goal
Owner fallback test.
""",
        encoding="utf-8",
    )

    # Card D: genuinely unassigned todo card
    card_d = cards_dir / "S3-01.md"
    card_d.write_text(
        """---
id: S3-01
title: "Truly Unassigned Card"
stage: S3
lane: core
gate: G3
status: todo
agent: null
created: "2026-12-08"
updated: "2026-12-09"
---

## Goal
Unassigned todo card.
""",
        encoding="utf-8",
    )

    snap = cns_site.site_snapshot(repo, epic_mod=epic_mod, lite=True)
    by_id = {it["id"]: it for it in snap.get("items", []) if it.get("item_kind") == "card"}
    assert by_id["S2-01"]["completed_by"] == "w2-dashboard-ui"
    assert by_id["S2-01"]["display_agent"] == "w2-dashboard-ui"
    assert by_id["S2-02"]["display_agent"] == "w1-worktree"
    assert by_id["S2-03"]["display_agent"] == "alice-owner"
    assert by_id["S3-01"]["display_agent"] == ""

    pm_nodes = {n["id"]: n for n in (snap.get("progress_map") or {}).get("nodes", [])}
    assert pm_nodes["S2-01"]["actor"] == "w2-dashboard-ui"
    assert pm_nodes["S2-02"]["actor"] == "w1-worktree"
    assert pm_nodes["S2-03"]["actor"] == "alice-owner"
    assert pm_nodes["S3-01"]["actor"] == ""

    js_script = r"""
const fs = require("fs");
const vm = require("vm");
const assert = require("assert");

const sandbox = {
  window: {
    __EOS_I18N_EN__: JSON.parse(fs.readFileSync("framework/site_assets/i18n/en.json", "utf8")),
    __EOS_I18N_META__: JSON.parse(fs.readFileSync("framework/site_assets/i18n/locales.json", "utf8")),
  },
  Intl,
  URLSearchParams,
  URL,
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
  Error,
  module: { exports: {} },
};
sandbox.globalThis = sandbox;
vm.runInNewContext(fs.readFileSync("framework/site_assets/app.js", "utf8"), sandbox);
const app = sandbox.module.exports;

const snap = %s;
const pm = app.buildProgressMapData(snap);
const nodeMap = new Map(pm.nodes.map((n) => [n.id, n]));

assert.strictEqual(app.resolveNodeDisplayAgent(nodeMap.get("S2-01")), "w2-dashboard-ui");
assert.strictEqual(app.resolveNodeDisplayAgent(nodeMap.get("S2-02")), "w1-worktree");
assert.strictEqual(app.resolveNodeDisplayAgent(nodeMap.get("S2-03")), "alice-owner");
assert.strictEqual(app.resolveNodeDisplayAgent(nodeMap.get("S3-01")), "");

const colUi = app.getActorColorVar("w2-dashboard-ui");
const colWt = app.getActorColorVar("w1-worktree");
const colOwn = app.getActorColorVar("alice-owner");
assert(colUi.startsWith("var(--actor-"));
assert(colWt.startsWith("var(--actor-"));
assert(colOwn.startsWith("var(--actor-"));
assert.strictEqual(app.getActorColorVar(""), "var(--text-muted)");

const nowMs = Date.parse("2026-12-09T09:00:00Z");
const subwayActor = app.buildSubwayMapSvgString(pm.nodes, pm.edges, { colorMode: "actor", nowMs });
const gridAgent = app.buildCompletionGridSvgString(pm.nodes, snap.epics, { colorMode: "agent", nowMs });
const ganttActor = app.buildGanttTimelineSvgString(pm.nodes, pm.edges, { colorMode: "actor", nowMs });
const legendHtml = app.renderProgressMapLegendHtml(pm.nodes, "agent");

assert(subwayActor.includes(colUi), "Subway Map must color completed card with completed_by color");
assert(subwayActor.includes('data-actor="w2-dashboard-ui"'));
assert(gridAgent.includes(colWt), "Completion Grid must color completed History worker card");
assert(gridAgent.includes('data-actor="w1-worktree"'));
assert(ganttActor.includes(">S2-01</text>") && ganttActor.includes(">· w2-dashboard-ui</text>"), "Narrow Gantt bar must show card ID + untruncated agent label");
assert(ganttActor.includes(">S2-02</text>") && ganttActor.includes(">· w1-worktree</text>"), "Narrow Gantt bar must show History worker untruncated");

// Also verify wide-bar single-label format `<card> · <agent>` inside the bar
const dec9Nodes = pm.nodes.filter((n) => n.id === "S2-01" || n.id === "S2-02");
const ganttWide = app.buildGanttTimelineSvgString(dec9Nodes, [], { colorMode: "agent", nowMs });
assert(ganttWide.includes("S2-01 · w2-dashboard-ui"), "Wide Gantt bar in Agent mode must display <card> · <agent>");
assert(ganttWide.includes("S2-02 · w1-worktree"), "Wide Gantt bar in Agent mode must display History worker");
assert(ganttActor.includes(colUi) && ganttActor.includes(colWt));
assert(legendHtml.includes("w2-dashboard-ui"));
assert(legendHtml.includes("w1-worktree"));
assert(legendHtml.includes("alice-owner"));
assert(legendHtml.includes("worker-1"));
assert(legendHtml.includes("Unassigned") && legendHtml.includes("(2)"));

console.log("AGENT_COLOR_MODE_OK");
""" % json.dumps(snap)
    out = _run_node(js_script)
    assert "AGENT_COLOR_MODE_OK" in out


def test_check_updates_rejects_get_and_static_export_omits_worktree_host_paths(tmp_path: Path) -> None:
    repo = _init_sample_repo(tmp_path)
    # 1. Inject a worktree host path onto a card and confirm build_site() static export strips it cleanly.
    card_path = repo / "specs" / "EPIC_001_TST" / "_cns" / "work" / "S1-01.md"
    raw = card_path.read_text(encoding="utf-8")
    fake_host_wt = "/Users/secret-dev/.gemini/antigravity/worktrees/conv-99/swarm-wt"
    card_path.write_text(
        raw.replace("status: done", f'status: done\nworktree: "{fake_host_wt}"'),
        encoding="utf-8",
    )
    built = cns_site.build_site(repo, tmp_path / "static_out")
    s1_item = next(it for it in built["snapshot"]["items"] if it.get("uid") == "EPIC_001_TST/S1-01")
    assert s1_item["has_worktree"] is True
    assert "worktree" not in s1_item
    for node in (built["snapshot"].get("progress_map") or {}).get("nodes") or []:
        assert "worktree" not in node
    cns_site.export_public_progress(repo, tmp_path / "public_out")
    pub_files = [p for p in (tmp_path / "public_out").rglob("*") if p.is_file()]
    assert pub_files
    for pf in pub_files:
        txt = pf.read_text(encoding="utf-8", errors="replace")
        assert fake_host_wt not in txt
        assert "/Users/secret-dev" not in txt

    # 2. Verify GET /api/check-updates is rejected (POST-only route, zero GET handler).
    site_src = (ROOT / "framework" / "cns_site.py").read_text(encoding="utf-8")
    assert site_src.count('if route_path == "/api/check-updates":') == 1
    srv = cns_site.create_live_server(repo, port=0, writable=True, epic_mod=epic_mod)
    try:
        code_get, _payload_get = _dispatch(srv, "GET", "/api/check-updates")
        assert code_get == 404
    finally:
        srv.server_close()
