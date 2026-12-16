"""Tests for EPIC_050_UWD S1-04: Upstream Drift Radar Dashboard UI, Live/Offline APIs,
Security Gates (Host/Origin/CSRF/Read-Only), RTL Safety, and 14-Locale i18n Parity.
"""

from __future__ import annotations

import http.client
import io
import json
import re
import shutil
import subprocess
import sys
import urllib.request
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
import cns_site  # noqa: E402
import cns_upstream  # noqa: E402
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
    yield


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


def _make_repo(tmp_path: Path, *, name: str = "uwd_repo", repo_id: str = "uwd-repo") -> Path:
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
        "validate:\n  worktree_check: false\n",
        encoding="utf-8",
    )
    (repo / ".gitignore").write_text(".cns-local/\n.cns-site/\n", encoding="utf-8")
    (repo / "README.md").write_text(f"# {repo_id}\n", encoding="utf-8")
    (repo / "adapters").mkdir(parents=True, exist_ok=True)
    (repo / "adapters" / "pkg.py").write_text("# adapter\n", encoding="utf-8")
    (repo / ".cns-local" / "secret_adapter").mkdir(parents=True, exist_ok=True)
    (repo / ".cns-local" / "secret_adapter" / "mod.py").write_text("# private\n", encoding="utf-8")
    epic.init_epic(repo / "specs" / "EPIC_001_UWD", "EPIC_001_UWD", "Upstream UI Epic", light=True)
    _git(repo, "add", "README.md", ".gitignore", "cns/cns_repo_config.yaml", "adapters/pkg.py", "specs")
    _git(repo, "commit", "-m", "init")
    return repo


def _write_upstream_manifest(
    repo: Path,
    *,
    enabled: bool = True,
    remediation_mode: str = "approve_pr",
    include_private: bool = False,
) -> Path:
    watches_block = (
        "    - id: fastapi-upstream\n"
        "      display_name: FastAPI\n"
        "      source_type: pypi_json\n"
        "      url: https://pypi.org/pypi/fastapi/json?token=secret_token_do_not_leak\n"
        "      last_audited_version: \"0.115.0\"\n"
        "      filter_mode: major_minor\n"
        "      severity: P1\n"
        "      owned_adapters:\n"
        "        - adapters/pkg.py\n"
    )
    if include_private:
        watches_block += (
            "    - id: secret-vendor\n"
            "      display_name: Secret Vendor\n"
            "      source_type: pypi_json\n"
            "      url: https://pypi.org/pypi/secret/json\n"
            "      last_audited_version: \"1.0.0\"\n"
            "      private: true\n"
            "      owned_adapters:\n"
            "        - .cns-local/secret_adapter/mod.py\n"
        )
    p = repo / "cns" / "upstream_watch.yaml"
    p.write_text(
        "schema_version: 1\n"
        "upstream_watch:\n"
        f"  enabled: {'true' if enabled else 'false'}\n"
        f"  remediation_mode: {remediation_mode}\n"
        "  check_interval_hours: 24\n"
        "  watches:\n"
        + watches_block,
        encoding="utf-8",
    )
    return p


def _write_drift_state(repo: Path, *, include_private: bool = False) -> None:
    state_dir = repo / ".cns-local"
    state_dir.mkdir(parents=True, exist_ok=True)
    entries: dict[str, Any] = {
        "fastapi-upstream": {
            "last_checked_epoch": 1765910400.0,
            "latest_seen_version": "0.116.0",
            "last_audited_version": "0.115.0",
            "status": "actionable_drift",
            "reason": "minor_bump",
            "bump_kind": "minor",
            "matched_signals": ["breaking"],
            "last_card_id": "INB-007",
            "last_card_version": "0.116.0",
        }
    }
    if include_private:
        entries["secret-vendor"] = {
            "last_checked_epoch": 1765910400.0,
            "latest_seen_version": "2.0.0",
            "last_audited_version": "1.0.0",
            "status": "actionable_drift",
            "reason": "major_bump",
            "bump_kind": "major",
            "matched_signals": [],
            "last_card_id": "INB-008",
            "last_card_version": "2.0.0",
        }
    (state_dir / "upstream_state.json").write_text(
        json.dumps({"schema_version": 1, "last_check_epoch": 1765910400.0, "entries": entries}, indent=2),
        encoding="utf-8",
    )


# ---------------------------------------------------------------------------
# 1. Offline Snapshot, Runtime Config & Zero Network Guarantee
# ---------------------------------------------------------------------------


def test_site_snapshot_and_build_site_include_upstream_watch_offline_without_network(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_repo(tmp_path)
    _write_upstream_manifest(repo, enabled=True, remediation_mode="approve_pr", include_private=True)
    _write_drift_state(repo, include_private=True)

    def _forbid_network(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("Outbound network call is forbidden during snapshot or site build!")

    monkeypatch.setattr(cns_upstream, "fetch_upstream_feed", _forbid_network)
    monkeypatch.setattr(urllib.request.OpenerDirector, "open", _forbid_network)

    snap_full = cns_site.site_snapshot(repo, exclude_private=False, epic_mod=epic)
    uw = snap_full["upstream_watch"]
    assert uw["enabled"] is True
    assert uw["remediation_mode"] == "approve_pr"
    assert uw["status"] == "drift"
    assert uw["last_checked_at"] == "2025-12-16T18:40:00Z"
    assert uw["counts"] == {"total": 2, "clean": 0, "actionable": 2, "error": 0}
    assert [it["id"] for it in uw["items"]] == ["fastapi-upstream", "secret-vendor"]
    fa = uw["items"][0]
    assert fa["current_version"] == "0.115.0"
    assert fa["latest_version"] == "0.116.0"
    assert fa["severity"] == "P1"
    assert fa["owned_adapters"] == ["adapters/pkg.py"]
    assert fa["last_card_id"] == "INB-007"

    # Zero raw host paths or secret URL tokens in serialized snapshot section
    dumped_full = json.dumps(uw)
    assert str(tmp_path) not in dumped_full
    assert "secret_token_do_not_leak" not in dumped_full

    # exclude_private=True hides private watches AND redacts INB-* card IDs
    snap_pub = cns_site.site_snapshot(repo, exclude_private=True, epic_mod=epic)
    uw_pub = snap_pub["upstream_watch"]
    assert [it["id"] for it in uw_pub["items"]] == ["fastapi-upstream"]
    assert uw_pub["counts"]["actionable"] == 1
    assert uw_pub["items"][0]["last_card_id"] is None
    assert "secret-vendor" not in json.dumps(uw_pub)

    # Static build_site embeds runtime null APIs and upstream_watch snapshot safely
    out_dir = tmp_path / "out_site"
    res = cns_site.build_site(repo, out_dir, exclude_private=True, epic_mod=epic)
    html_text = Path(res["index_path"]).read_text(encoding="utf-8")
    assert "settingsUpstreamWatchMount" in html_text
    assert "overviewUpstreamRadarHost" in html_text
    assert '"upstream_status_api": null' in html_text
    assert '"upstream_check_api": null' in html_text
    assert '"upstream_ack_api": null' in html_text

    # Untrusted forced_readonly suppresses write APIs in rendered runtime_cfg
    ro_html = cns_site.render_site_html(
        snap_pub,
        live_api_url="/api/snapshot.json",
        writable=True,
        csrf_token="tok",
        untrusted_forced_readonly=True,
    )
    assert '"upstream_status_api": "/api/upstream/status"' in ro_html
    assert '"upstream_check_api": null' in ro_html
    assert '"upstream_ack_api": null' in ro_html


# ---------------------------------------------------------------------------
# 2. Live HTTP Routes & Security Gates (GET status, POST check, POST ack)
# ---------------------------------------------------------------------------


def test_http_upstream_routes_security_gates_dry_run_and_ack(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_repo(tmp_path)
    _write_upstream_manifest(repo, enabled=False, remediation_mode="report_only")

    # Verify zero network calls when disabled
    def _boom_fetch(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("fetch_upstream_feed must not run when disabled or offline")

    monkeypatch.setattr(cns_upstream, "fetch_upstream_feed", _boom_fetch)

    srv_ro = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=False, epic_mod=epic)
    try:
        st_get, body_get = _dispatch(srv_ro, "GET", "/api/upstream/status")
        assert st_get == 200
        assert body_get["ok"] is True
        assert body_get["enabled"] is False
        assert body_get["status"] == "disabled"

        for post_path, payload in (
            ("/api/upstream/check", {"offline": False, "card": False}),
            ("/api/upstream/ack", {"entry_id": "fastapi-upstream", "version": "0.116.0"}),
        ):
            st_ro, body_ro = _dispatch(
                srv_ro,
                "POST",
                post_path,
                body=payload,
                headers={"X-SwarmCNS-CSRF": srv_ro.cns_csrf_token},
            )
            assert st_ro == 405
            assert body_ro["error"] == "read_only_server"
    finally:
        srv_ro.server_close()

    # Forced readonly trust lock must also block mutating POSTs (405)
    srv_forced_ro = cns_site.create_live_server(
        repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic
    )
    try:
        primary_ctx = srv_forced_ro.cns_repo_registry[next(iter(srv_forced_ro.cns_repo_registry))]
        primary_ctx.forced_readonly = True
        primary_ctx.writable = False
        st_fr, body_fr = _dispatch(
            srv_forced_ro,
            "POST",
            "/api/upstream/check",
            body={"card": False},
            headers={"X-SwarmCNS-CSRF": srv_forced_ro.cns_csrf_token},
        )
        assert st_fr == 405
        assert body_fr["error"] == "read_only_server"
    finally:
        srv_forced_ro.server_close()

    # Writable server: Host / Origin / CSRF gates + disabled check + live check + ack
    srv_wr = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic)
    try:
        hdrs = {"X-SwarmCNS-CSRF": srv_wr.cns_csrf_token}
        for post_path, payload in (
            ("/api/upstream/check", {"card": False}),
            ("/api/upstream/ack", {"entry_id": "fastapi-upstream", "version": "0.116.0"}),
        ):
            st_h, _ = _dispatch(srv_wr, "POST", post_path, body=payload, headers=hdrs, host="evil.example:8765")
            assert st_h == 403
            st_o, _ = _dispatch(
                srv_wr,
                "POST",
                post_path,
                body=payload,
                headers={**hdrs, "Origin": "http://evil.example:9999"},
            )
            assert st_o == 403
            st_c, body_c = _dispatch(
                srv_wr, "POST", post_path, body=payload, headers={"X-SwarmCNS-CSRF": "wrong-token"}
            )
            assert st_c == 403
            assert body_c["error"] == "invalid_csrf"

        # When enabled: false, POST /api/upstream/check returns disabled with 0 network calls
        st_dis, body_dis = _dispatch(srv_wr, "POST", "/api/upstream/check", body={"card": False}, headers=hdrs)
        assert st_dis == 200
        assert body_dis["enabled"] is False
        assert body_dis["status"] == "disabled"

        # Now enable upstream_watch and simulate a live feed response
        manifest_path = _write_upstream_manifest(repo, enabled=True, remediation_mode="approve_pr")
        fetch_calls: list[str] = []
        _orig_validate_url = cns_upstream.validate_upstream_url

        def _fake_validate_url(url: str, *, resolve_dns: bool = True) -> tuple[str, list[str]]:
            return _orig_validate_url(url, resolve_dns=False)

        def _fake_fetch(url: str, **_kwargs: Any) -> dict[str, Any]:
            fetch_calls.append(url)
            return {
                "status": 200,
                "body": json.dumps(
                    {
                        "info": {"version": "0.116.0", "name": "fastapi"},
                        "releases": {"0.116.0": []},
                    }
                ).encode("utf-8"),
                "etag": '"etag-116"',
                "last_modified": None,
                "content_type": "application/json",
            }

        monkeypatch.setattr(cns_upstream, "validate_upstream_url", _fake_validate_url)
        monkeypatch.setattr(cns_upstream, "fetch_upstream_feed", _fake_fetch)

        # Offline check makes 0 network calls
        st_off, body_off = _dispatch(
            srv_wr, "POST", "/api/upstream/check", body={"offline": True, "card": False}, headers=hdrs
        )
        assert st_off == 200
        assert body_off["offline"] is True
        assert fetch_calls == []

        # Dry-run check fetches feed, reports 1 actionable drift, does NOT write upstream_state.json
        st_dry, body_dry = _dispatch(
            srv_wr, "POST", "/api/upstream/check", body={"offline": False, "card": False}, headers=hdrs
        )
        assert st_dry == 200
        assert len(fetch_calls) == 1
        assert body_dry["dry_run"] is True
        assert body_dry["actionable"] == 1
        assert body_dry["summary"]["status"] == "drift"
        assert body_dry["summary"]["items"][0]["latest_version"] == "0.116.0"
        assert not (repo / ".cns-local" / "upstream_state.json").exists()

        # Card=True creates deduplicated INB-* card when drift is detected and updates upstream_state.json
        st_card, body_card = _dispatch(
            srv_wr,
            "POST",
            "/api/upstream/check",
            body={"offline": False, "card": True},
            headers=hdrs,
        )
        assert st_card == 200
        assert body_card["actionable"] == 1
        assert len(body_card["cards_created"]) == 1
        assert "card_path" not in body_card["cards_created"][0]
        assert body_card["summary"]["status"] == "drift"
        assert body_card["snapshot"]["upstream_watch"]["status"] == "drift"

        # Validation error on empty ack params
        st_bad_ack, body_bad_ack = _dispatch(
            srv_wr, "POST", "/api/upstream/ack", body={"entry_id": "", "version": "0.116.0"}, headers=hdrs
        )
        assert st_bad_ack == 400
        assert body_bad_ack["error"] == "invalid_ack_params"

        # Valid POST /api/upstream/ack updates manifest last_audited_version + upstream_state.json + invalidates snapshot
        st_ack, body_ack = _dispatch(
            srv_wr,
            "POST",
            "/api/upstream/ack",
            body={"entry_id": "fastapi-upstream", "version": "0.116.0"},
            headers=hdrs,
        )
        assert st_ack == 200
        assert body_ack["ok"] is True
        assert body_ack["acked_version"] == "0.116.0"
        assert body_ack["acked_by"] == "dashboard"
        assert body_ack["manifest_updated"] is True
        assert body_ack["summary"]["status"] == "clean"
        assert body_ack["snapshot"]["upstream_watch"]["status"] == "clean"
        ack_no_snap = {k: v for k, v in body_ack.items() if k != "snapshot"}
        assert str(tmp_path) not in json.dumps(ack_no_snap)
        assert str(tmp_path) not in json.dumps(body_ack["snapshot"]["upstream_watch"])

        assert "0.116.0" in manifest_path.read_text(encoding="utf-8")
        state_obj = json.loads((repo / ".cns-local" / "upstream_state.json").read_text(encoding="utf-8"))
        assert state_obj["entries"]["fastapi-upstream"]["last_audited_version"] == "0.116.0"
        assert state_obj["entries"]["fastapi-upstream"]["status"] == "checked_clean"
    finally:
        srv_wr.server_close()


# ---------------------------------------------------------------------------
# 3. 14-Locale Parity & Zero Hardcoded English in UI Assets
# ---------------------------------------------------------------------------


EXPECTED_UPSTREAM_KEYS = (
    "overview.upstream_clean_msg",
    "overview.upstream_configure_btn",
    "overview.upstream_last_checked",
    "overview.upstream_more_items",
    "overview.upstream_never_checked",
    "overview.upstream_radar_title",
    "overview.upstream_status_actionable",
    "overview.upstream_status_clean",
    "overview.upstream_status_error",
    "settings.upstream_ack_btn",
    "settings.upstream_ack_failed",
    "settings.upstream_ack_toast",
    "settings.upstream_acking",
    "settings.upstream_adapters_label",
    "settings.upstream_badge_actionable",
    "settings.upstream_badge_clean",
    "settings.upstream_badge_disabled",
    "settings.upstream_badge_error",
    "settings.upstream_badge_static",
    "settings.upstream_check_btn",
    "settings.upstream_check_clean_toast",
    "settings.upstream_check_drift_toast",
    "settings.upstream_check_failed",
    "settings.upstream_checking",
    "settings.upstream_clean_msg",
    "settings.upstream_cli_label",
    "settings.upstream_disabled_hint",
    "settings.upstream_last_checked",
    "settings.upstream_live_required",
    "settings.upstream_mode_approve_pr",
    "settings.upstream_mode_autopilot_patch",
    "settings.upstream_mode_label",
    "settings.upstream_mode_report_only",
    "settings.upstream_never_checked",
    "settings.upstream_readonly_hint",
    "settings.upstream_refresh_btn",
    "settings.upstream_subtitle",
    "settings.upstream_title",
    "settings.upstream_watched_summary",
)


def test_upstream_i18n_39_keys_all_14_locales_and_no_hardcoded_english() -> None:
    locales = [e["code"] for e in json.loads((I18N_DIR / "locales.json").read_text(encoding="utf-8"))]
    assert len(locales) == 14
    en_cat = json.loads((I18N_DIR / "en.json").read_text(encoding="utf-8"))

    for key in EXPECTED_UPSTREAM_KEYS:
        assert key in en_cat and en_cat[key].strip()

    for code in locales:
        cat = json.loads((I18N_DIR / f"{code}.json").read_text(encoding="utf-8"))
        assert list(cat.keys()) == sorted(cat.keys()), f"{code}.json keys must stay sorted"
        for key in EXPECTED_UPSTREAM_KEYS:
            assert key in cat and isinstance(cat[key], str) and cat[key].strip()
        if code != "en":
            # Allow genuine single-word technical cognates (e.g. "Error" in Spanish) while enforcing >=90% distinct native translations
            same_keys = [k for k in EXPECTED_UPSTREAM_KEYS if cat[k] == en_cat[k]]
            assert len(same_keys) <= 2, f"Too many untranslated keys in {code}.json: {same_keys}"
            for k in same_keys:
                assert " " not in cat[k], f"Multi-word English placeholder copied into {code}.json[{k!r}]"

    zh_cat = json.loads((I18N_DIR / "zh.json").read_text(encoding="utf-8"))
    zhtw_cat = json.loads((I18N_DIR / "zh-TW.json").read_text(encoding="utf-8"))
    diffs = sum(1 for k in EXPECTED_UPSTREAM_KEYS if zh_cat[k] != zhtw_cat[k])
    assert diffs >= len(EXPECTED_UPSTREAM_KEYS) * 0.85

    app_js = (ASSETS_DIR / "app.js").read_text(encoding="utf-8")
    assert "settingsUpstreamWatchMount" in app_js
    assert "overviewUpstreamRadarHost" in app_js
    assert app_js.count("function renderUpstreamWatchSettingsSection(") == 1
    assert app_js.count("function resolveUpstreamWatchFallbackFromSnapshot(") == 1
    assert app_js.count("function renderOverviewUpstreamRadar(") == 1
    assert "renderUpstreamWatchSettingsSection" in app_js
    assert "renderOverviewUpstreamRadar" in app_js

    # Verify our new upstream UI functions contain zero hardcoded English visible literals
    start_idx = app_js.index("function resolveUpstreamWatchFallbackFromSnapshot()")
    end_idx = app_js.index("const MODEL_TASK_SURFACES =", start_idx)
    upstream_block = app_js[start_idx:end_idx]
    for banned in (
        "\"Upstream Drift Radar\"",
        "\"Run Dry-Run Check\"",
        "\"Acknowledge\"",
        "\"Configure Radar\"",
        "\"Disabled (Opt-In)\"",
        "\"Report Only\"",
        "\"Approve PR\"",
        "\"Autopilot Patch\"",
        "\"Static / Offline\"",
    ):
        assert banned not in upstream_block, f"Hardcoded English literal {banned} found in app.js upstream UI"


# ---------------------------------------------------------------------------
# 4. Node DOM Sandbox UI Tests (Default-OFF, Opted-In Drift, Dry-Run, Ack, RTL)
# ---------------------------------------------------------------------------


def test_node_upstream_radar_settings_and_overview_rtl() -> None:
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

const disabledSnap = {
  meta: { repo_id: "uwd-repo", repo_name: "UWD Repo", counts: {} },
  streams: [],
  epics: [],
  items: [],
  decisions: [],
  owner_inbox: [],
  dag: { nodes: [], edges: [] },
  knowledge: { nodes: [], edges: [] },
  audit: { stale_evidence: [], awaiting_owner: [], overdue_ledger: [], parse_errors: [] },
  upstream_watch: {
    ok: true,
    enabled: false,
    manifest_exists: false,
    remediation_mode: "report_only",
    last_checked_at: null,
    status: "disabled",
    counts: { total: 0, clean: 0, actionable: 0, error: 0 },
    items: [],
    error: null,
  },
};

const driftSummary = {
  ok: true,
  enabled: true,
  manifest_exists: true,
  remediation_mode: "approve_pr",
  last_checked_at: "2026-12-16T18:40:00Z",
  status: "drift",
  counts: { total: 1, clean: 0, actionable: 1, error: 0 },
  items: [
    {
      id: "fastapi-upstream",
      display_name: "FastAPI",
      status: "actionable_drift",
      actionable: true,
      severity: "P1",
      current_version: "0.115.0",
      last_audited_version: "0.115.0",
      latest_version: "0.116.0",
      owned_adapters: ["adapters/pkg.py"],
      reason: "minor_bump",
    },
  ],
  error: null,
};

const cleanSummary = {
  ok: true,
  enabled: true,
  manifest_exists: true,
  remediation_mode: "approve_pr",
  last_checked_at: "2026-12-16T18:45:00Z",
  status: "clean",
  counts: { total: 1, clean: 1, actionable: 0, error: 0 },
  items: [
    {
      id: "fastapi-upstream",
      display_name: "FastAPI",
      status: "checked_clean",
      actionable: false,
      severity: "P1",
      current_version: "0.116.0",
      last_audited_version: "0.116.0",
      latest_version: "0.116.0",
      owned_adapters: ["adapters/pkg.py"],
      reason: "acked",
    },
  ],
  error: null,
};

let currentUpstreamStatus = disabledSnap.upstream_watch;
const csrfTok = "csrf-uwd-123";
const requests = [];

const sandbox = {
  window: {
    innerWidth: 1440,
    location: { hash: "#overview", search: "", pathname: "/", href: "http://127.0.0.1:8765/" },
    history: { replaceState() {} },
    localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
    matchMedia: () => ({ matches: false, addEventListener() {} }),
    addEventListener() {},
    __EOS_SNAPSHOT__: disabledSnap,
    __EOS_LIVE_API__: "/api/snapshot.json",
    __EOS_RUNTIME__: {
      live_api: "/api/snapshot.json",
      writable: true,
      csrf_token: csrfTok,
      settings_api: "/api/settings",
      streams_settings_api: "/api/streams/settings",
      upstream_status_api: "/api/upstream/status",
      upstream_check_api: "/api/upstream/check",
      upstream_ack_api: "/api/upstream/ack",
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
    if (url === "/api/upstream/status" && method === "GET") {
      return { ok: true, status: 200, headers: { get: () => null }, json: async () => currentUpstreamStatus };
    }
    if (url === "/api/upstream/check" && method === "POST") {
      assert.strictEqual(hdrs["X-SwarmCNS-CSRF"], csrfTok);
      assert.strictEqual(bodyObj.card, false);
      return { ok: true, status: 200, headers: { get: () => null }, json: async () => ({ ok: true, enabled: true, actionable: 1, summary: driftSummary }) };
    }
    if (url === "/api/upstream/ack" && method === "POST") {
      assert.strictEqual(hdrs["X-SwarmCNS-CSRF"], csrfTok);
      assert.strictEqual(bodyObj.entry_id, "fastapi-upstream");
      assert.strictEqual(bodyObj.version, "0.116.0");
      currentUpstreamStatus = cleanSummary;
      return { ok: true, status: 200, headers: { get: () => null }, json: async () => ({ ok: true, summary: cleanSummary, snapshot: { ...disabledSnap, upstream_watch: cleanSummary } }) };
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
  // 1. Default-OFF: Overview has zero clutter; Settings shows Disabled (Opt-In) + LTR CLI commands
  app.renderOverview();
  const ovHostOff = byId.get("overviewUpstreamRadarHost");
  assert(ovHostOff && ovHostOff.children.length === 0, "Default-OFF repo must render zero Overview Upstream Radar clutter");

  await app.openSettingsModal();
  const stCardOff = byId.get("upstreamWatchSettingsCard");
  assert(stCardOff, "Settings Upstream Drift Radar card must render even when disabled");
  assert.strictEqual(byId.get("upstreamWatchStatusBadge").textContent, enCatalog["settings.upstream_badge_disabled"]);
  assert(byId.get("upstreamWatchModeBadge").textContent.includes(enCatalog["settings.upstream_mode_report_only"]));
  const offNodes = walkAll(stCardOff);
  assert(offNodes.some((n) => n.textContent === "cns upstream init" && n.getAttribute("dir") === "ltr"));

  // 2. Opted-in + Actionable Drift in Arabic RTL
  await app.__EOS_I18N_API__.setLocale("ar");
  assert.strictEqual(root.dir, "rtl");
  currentUpstreamStatus = driftSummary;
  app.setTestSnapshot({ ...disabledSnap, upstream_watch: driftSummary });
  app.renderOverview();

  const ovCard = byId.get("overviewUpstreamRadarCard");
  assert(ovCard, "Overview Upstream Drift Radar card must render when enabled=true");
  assert(byId.get("overviewUpstreamRadarModeBadge").textContent === arCatalog["settings.upstream_mode_approve_pr"]);
  const ovNodes = walkAll(ovCard);
  assert(ovNodes.some((n) => n.textContent === "0.115.0 -> 0.116.0" && n.getAttribute("dir") === "ltr"));
  assert(byId.get("overviewConfigureRadarBtn").textContent === arCatalog["overview.upstream_configure_btn"]);

  // Click Configure Radar opens Settings General tab
  byId.get("overviewConfigureRadarBtn").click();
  await new Promise((r) => setTimeout(r, 25));

  const stList = byId.get("upstreamWatchList");
  assert(stList && stList.children.length === 1);
  const stNodes = walkAll(byId.get("upstreamWatchSettingsCard"));
  assert(stNodes.some((n) => n.textContent === "0.115.0 -> 0.116.0" && n.getAttribute("dir") === "ltr"));
  assert(stNodes.some((n) => n.textContent === "adapters/pkg.py" && n.getAttribute("dir") === "ltr"));
  assert(stNodes.some((n) => n.textContent === "cns upstream ack fastapi-upstream --version 0.116.0" && n.getAttribute("dir") === "ltr"));

  // Click Run Dry-Run Check (button must re-enable after success!)
  const chkBtn = byId.get("upstreamWatchCheckBtn");
  assert(chkBtn && chkBtn.textContent === arCatalog["settings.upstream_check_btn"]);
  chkBtn.click();
  await new Promise((r) => setTimeout(r, 25));
  assert.strictEqual(requests.filter((r) => r.url === "/api/upstream/check" && r.method === "POST").length, 1);
  assert.strictEqual(byId.get("upstreamWatchCheckBtn").disabled, false, "Check button must re-enable on success");

  // Click Run Dry-Run Check when API fails -> button must re-enable on failure!
  const origFetch = sandbox.fetch;
  sandbox.fetch = async (url, init = {}) => {
    if (url === "/api/upstream/check") {
      return { ok: false, status: 500, headers: { get: () => null }, json: async () => ({ ok: false, error: "boom" }) };
    }
    if (url === "/api/upstream/ack") {
      throw new Error("network down");
    }
    return origFetch(url, init);
  };
  byId.get("upstreamWatchCheckBtn").click();
  await new Promise((r) => setTimeout(r, 25));
  assert.strictEqual(byId.get("upstreamWatchCheckBtn").disabled, false, "Check button must re-enable on HTTP error");

  // Click Acknowledge when fetch throws -> ack button must re-enable on exception!
  const ackBtnFail = walkAll(byId.get("upstreamWatchSettingsCard")).find((n) => n.dataset && n.dataset.upstreamAckId === "fastapi-upstream");
  assert(ackBtnFail);
  ackBtnFail.click();
  await new Promise((r) => setTimeout(r, 25));
  assert.strictEqual(ackBtnFail.disabled, false, "Ack button must re-enable on fetch exception");
  sandbox.fetch = origFetch;

  // Click Acknowledge (success)
  const ackBtn = walkAll(byId.get("upstreamWatchSettingsCard")).find((n) => n.dataset && n.dataset.upstreamAckId === "fastapi-upstream");
  assert(ackBtn && ackBtn.textContent === arCatalog["settings.upstream_ack_btn"]);
  ackBtn.click();
  await new Promise((r) => setTimeout(r, 25));
  assert.strictEqual(requests.filter((r) => r.url === "/api/upstream/ack" && r.method === "POST").length, 1);
  assert.strictEqual(byId.get("upstreamWatchStatusBadge").textContent, arCatalog["settings.upstream_badge_clean"]);
  assert(byId.get("upstreamWatchCleanMsg"), "Clean message should render after Acknowledge");
  assert.strictEqual(byId.get("overviewUpstreamRadarStatusBadge").textContent, arCatalog["overview.upstream_status_clean"]);

  // Multi-item Acknowledge success: remaining item's ack button must be enabled
  const twoDriftSummary = {
    ...driftSummary,
    counts: { total: 2, clean: 0, actionable: 2, error: 0 },
    items: [
      driftSummary.items[0],
      {
        id: "second-upstream",
        display_name: "Second",
        status: "actionable_drift",
        actionable: true,
        severity: "P2",
        current_version: "1.0.0",
        last_audited_version: "1.0.0",
        latest_version: "1.1.0",
        owned_adapters: ["adapters/pkg.py"],
        reason: "minor_bump",
      },
    ],
  };
  currentUpstreamStatus = twoDriftSummary;
  sandbox.fetch = async (url, init = {}) => {
    if (url === "/api/upstream/ack") {
      return {
        ok: true,
        status: 200,
        headers: { get: () => null },
        json: async () => ({
          ok: true,
          summary: {
            ...twoDriftSummary,
            counts: { total: 2, clean: 1, actionable: 1, error: 0 },
            items: [{ ...twoDriftSummary.items[0], status: "checked_clean", actionable: false }, twoDriftSummary.items[1]],
          },
          snapshot: disabledSnap,
        }),
      };
    }
    return origFetch(url, init);
  };
  await app.openSettingsModal();
  const ackBtnMulti = walkAll(byId.get("upstreamWatchSettingsCard")).find((n) => n.dataset && n.dataset.upstreamAckId === "fastapi-upstream");
  assert(ackBtnMulti);
  ackBtnMulti.click();
  await new Promise((r) => setTimeout(r, 25));
  const remAckBtn = walkAll(byId.get("upstreamWatchSettingsCard")).find((n) => n.dataset && n.dataset.upstreamAckId === "second-upstream");
  assert(remAckBtn && remAckBtn.disabled === false, "Remaining ack button must stay enabled after acking another item");
  sandbox.fetch = origFetch;

  // 3. Static / Offline fallback
  sandbox.window.__EOS_RUNTIME__.upstream_status_api = null;
  sandbox.window.__EOS_RUNTIME__.upstream_check_api = null;
  sandbox.window.__EOS_RUNTIME__.upstream_ack_api = null;
  sandbox.window.__EOS_RUNTIME__.writable = false;
  app.setTestSnapshot(disabledSnap);
  await app.openSettingsModal();
  assert.strictEqual(byId.get("upstreamWatchStatusBadge").textContent, arCatalog["settings.upstream_badge_static"]);
  const roNodes = walkAll(byId.get("upstreamWatchSettingsCard"));
  assert(roNodes.some((n) => n.textContent === arCatalog["settings.upstream_live_required"]));

  console.log("NODE_UPSTREAM_RADAR_UI_OK");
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
    assert "NODE_UPSTREAM_RADAR_UI_OK" in proc.stdout


def test_http_upstream_exclude_private_redaction_ack_guard_and_subset_counts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_repo(tmp_path, name="uwd_priv_repo", repo_id="uwd-priv")
    manifest_path = repo / "cns" / "upstream_watch.yaml"
    manifest_path.write_text(
        "schema_version: 1\n"
        "upstream_watch:\n"
        "  enabled: true\n"
        "  remediation_mode: report_only\n"
        "  watches:\n"
        "    - id: fastapi-upstream\n"
        "      display_name: FastAPI\n"
        "      source_type: pypi_json\n"
        "      url: https://pypi.org/pypi/fastapi/json\n"
        "      last_audited_version: \"0.115.0\"\n"
        "      owned_adapters:\n"
        "        - adapters/pkg.py\n"
        "    - id: clean-upstream\n"
        "      display_name: CleanPkg\n"
        "      source_type: pypi_json\n"
        "      url: https://pypi.org/pypi/cleanpkg/json\n"
        "      last_audited_version: \"1.0.0\"\n"
        "      owned_adapters:\n"
        "        - adapters/pkg.py\n"
        "    - id: secret-vendor\n"
        "      display_name: Secret Vendor\n"
        "      source_type: pypi_json\n"
        "      url: https://pypi.org/pypi/secret/json\n"
        "      last_audited_version: \"1.0.0\"\n"
        "      private: true\n"
        "      owned_adapters:\n"
        "        - .cns-local/secret_adapter/mod.py\n",
        encoding="utf-8",
    )
    _orig_validate_url = cns_upstream.validate_upstream_url
    monkeypatch.setattr(cns_upstream, "validate_upstream_url", lambda url, resolve_dns=True: _orig_validate_url(url, resolve_dns=False))

    def _fake_fetch(url: str, **_kwargs: Any) -> dict[str, Any]:
        if "cleanpkg" in url:
            ver = "1.0.0"
        elif "secret" in url:
            ver = "2.0.0"
        else:
            ver = "0.116.0"
        return {
            "status": 200,
            "body": json.dumps({"info": {"version": ver}, "releases": {ver: []}}).encode("utf-8"),
            "etag": None,
            "last_modified": None,
            "content_type": "application/json",
        }

    monkeypatch.setattr(cns_upstream, "fetch_upstream_feed", _fake_fetch)

    srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, exclude_private=True, epic_mod=epic)
    try:
        hdrs = {"X-SwarmCNS-CSRF": srv.cns_csrf_token}

        # 1. POST /api/upstream/check with card=True + exclude_private=True redacts cards_created AND cards_deduplicated
        st1, body1 = _dispatch(srv, "POST", "/api/upstream/check", body={"card": True}, headers=hdrs)
        assert st1 == 200
        assert len(body1["cards_created"]) == 1
        assert body1["cards_created"][0]["card_id"] is None
        assert body1["results"][0]["card_id"] is None
        assert "secret-vendor" not in json.dumps(body1["results"])

        st2, body2 = _dispatch(srv, "POST", "/api/upstream/check", body={"card": True}, headers=hdrs)
        assert st2 == 200
        assert len(body2["cards_deduplicated"]) == 1
        assert body2["cards_deduplicated"][0]["card_id"] is None

        # 2. Subset entry_ids recomputes summary["counts"] across ALL merged watches (1 actionable + 1 clean = total 2)
        st_sub, body_sub = _dispatch(
            srv,
            "POST",
            "/api/upstream/check",
            body={"card": False, "entry_ids": ["clean-upstream"]},
            headers=hdrs,
        )
        assert st_sub == 200
        assert body_sub["checked"] == 1
        assert body_sub["summary"]["counts"] == {"total": 2, "clean": 1, "actionable": 1, "error": 0}
        assert body_sub["summary"]["status"] == "drift"

        # 3. POST /api/upstream/ack on private watch with exclude_private=True returns 404 (same as absent) & does NOT mutate
        state_before = (repo / ".cns-local" / "upstream_state.json").read_text(encoding="utf-8")
        manifest_before = manifest_path.read_text(encoding="utf-8")
        st_priv, body_priv = _dispatch(
            srv,
            "POST",
            "/api/upstream/ack",
            body={"entry_id": "secret-vendor", "version": "2.0.0"},
            headers=hdrs,
        )
        st_missing, body_missing = _dispatch(
            srv,
            "POST",
            "/api/upstream/ack",
            body={"entry_id": "does-not-exist", "version": "2.0.0"},
            headers=hdrs,
        )
        assert st_priv == 404
        assert st_missing == 404
        assert body_priv == body_missing
        assert (repo / ".cns-local" / "upstream_state.json").read_text(encoding="utf-8") == state_before
        assert manifest_path.read_text(encoding="utf-8") == manifest_before

        # Public watch still acks cleanly
        st_pub, body_pub = _dispatch(
            srv,
            "POST",
            "/api/upstream/ack",
            body={"entry_id": "fastapi-upstream", "version": "0.116.0"},
            headers=hdrs,
        )
        assert st_pub == 200
        assert body_pub["ok"] is True
        assert body_pub["summary"]["status"] == "clean"
    finally:
        srv.server_close()
