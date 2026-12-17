"""Automated tests for EPIC_052_P25 S1-04:
1. FinOps Auto-Import IDE Costs config schema & validators (cns_config.py) — strictly default OFF.
2. GET/POST /api/settings & RUNTIME hydration (CSRF, Host, read-only, bounds validation 5..1440).
3. GET /api/finops/leaderboard pass-through of summary & row cache_hit_pct / cache_hit_ratio.
4. Dashboard FinOps Cache Hit % KPI + column, Settings UI, throttled auto-ingest, and 14-locale RTL sync.
5. $0 local Chat Assistant responses for OpenCode hooks, FinOps Cache Hit %, Auto-Import IDE Costs, and cns site service.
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
import cns_control  # noqa: E402
import cns_finops  # noqa: E402
import cns_site  # noqa: E402
import epic  # noqa: E402
import streams  # noqa: E402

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

NEW_FINOPS_UI_I18N_KEYS = (
    "finops.col_cache_hit",
    "finops.kpi_cache_hit",
    "settings.finops_auto_ingest_cooldown_15",
    "settings.finops_auto_ingest_cooldown_180",
    "settings.finops_auto_ingest_cooldown_30",
    "settings.finops_auto_ingest_cooldown_5",
    "settings.finops_auto_ingest_cooldown_60",
    "settings.finops_auto_ingest_cooldown_custom",
    "settings.finops_auto_ingest_cooldown_invalid",
    "settings.finops_auto_ingest_cooldown_label",
    "settings.finops_auto_ingest_enable_label",
    "settings.finops_auto_ingest_readonly_hint",
    "settings.finops_auto_ingest_save_btn",
    "settings.finops_auto_ingest_save_failed",
    "settings.finops_auto_ingest_saved_toast",
    "settings.finops_auto_ingest_state_off",
    "settings.finops_auto_ingest_state_on",
    "settings.finops_auto_ingest_subtitle",
    "settings.finops_auto_ingest_title",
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


def _init_test_repo(repo: Path, *, repo_id: str = "finops-ux-test") -> Path:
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
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "init finops ux test repo")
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


def test_finops_config_defaults_clamping_and_validation() -> None:
    assert cns_config.load_finops_config(None) == {
        "auto_ingest_enabled": False,
        "auto_ingest_cooldown_minutes": 15,
    }
    assert cns_config.load_finops_config({}) == {
        "auto_ingest_enabled": False,
        "auto_ingest_cooldown_minutes": 15,
    }
    assert cns_config.load_finops_config(
        {"finops": {"auto_ingest_enabled": True, "auto_ingest_cooldown_minutes": 1}}
    ) == {
        "auto_ingest_enabled": True,
        "auto_ingest_cooldown_minutes": 5,
    }
    assert cns_config.load_finops_config(
        {"finops": {"auto_ingest_enabled": False, "auto_ingest_cooldown_minutes": 9999}}
    ) == {
        "auto_ingest_enabled": False,
        "auto_ingest_cooldown_minutes": 1440,
    }

    assert cns_config.validate_finops_config(None) == []
    assert cns_config.validate_finops_config({}) == []
    assert cns_config.validate_finops_config({"finops": {}}) == []
    assert (
        cns_config.validate_finops_config(
            {"finops": {"auto_ingest_enabled": True, "auto_ingest_cooldown_minutes": 60}}
        )
        == []
    )

    assert cns_config.validate_finops_config({"finops": "bad"}) == ["finops must be a mapping"]
    assert cns_config.validate_finops_config({"finops": {"unknown_key": 1}})
    assert cns_config.validate_finops_config({"finops": {"auto_ingest_enabled": "yes"}})
    assert cns_config.validate_finops_config({"finops": {"auto_ingest_cooldown_minutes": 4}})
    assert cns_config.validate_finops_config({"finops": {"auto_ingest_cooldown_minutes": 1441}})
    assert cns_config.validate_finops_config({"finops": {"auto_ingest_cooldown_minutes": True}})


def test_http_settings_finops_auto_ingest_and_leaderboard_cache_hit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_test_repo(tmp_path / "srv_finops")
    srv = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=True, epic_mod=epic)
    try:
        csrf_hdr = {"X-SwarmCNS-CSRF": srv.cns_csrf_token}

        # 1. Default GET /api/settings exposes auto_ingest_enabled=False & cooldown=15
        st_get, data_get = _dispatch(srv, "GET", "/api/settings")
        assert st_get == 200
        assert data_get["finops"] == {
            "auto_ingest_enabled": False,
            "auto_ingest_cooldown_minutes": 15,
        }
        assert data_get["finops_auto_ingest_enabled"] is False
        assert data_get["finops_auto_ingest_cooldown_minutes"] == 15

        # Rendered HTML embeds runtime defaults
        st_html, html_res = _dispatch(srv, "GET", "/")
        assert st_html == 200
        assert '"finops_auto_ingest_enabled": false' in html_res["raw"]
        assert '"finops_auto_ingest_cooldown_minutes": 15' in html_res["raw"]

        # 2. Missing CSRF rejected 403; invalid Host rejected 403
        st_no_csrf, _ = _dispatch(
            srv,
            "POST",
            "/api/settings",
            body={"scope": "repo", "finops": {"auto_ingest_enabled": True, "auto_ingest_cooldown_minutes": 30}},
        )
        assert st_no_csrf == 403

        st_bad_host, _ = _dispatch(
            srv,
            "POST",
            "/api/settings",
            headers=csrf_hdr,
            host="evil.example.com",
            body={"scope": "repo", "finops": {"auto_ingest_enabled": True, "auto_ingest_cooldown_minutes": 30}},
        )
        assert st_bad_host == 403

        # 3. Bounds validation rejects <5 and >1440 with 400
        for bad_cd in (0, 4, 1441, "15", True):
            st_bad, err_bad = _dispatch(
                srv,
                "POST",
                "/api/settings",
                headers=csrf_hdr,
                body={"scope": "repo", "finops": {"auto_ingest_enabled": True, "auto_ingest_cooldown_minutes": bad_cd}},
            )
            assert st_bad == 400
            assert err_bad["error"] == "invalid_finops_settings"

        # 4. Valid save persists to cns_repo_config.yaml and reflects in GET /api/settings + HTML RUNTIME
        st_ok, data_ok = _dispatch(
            srv,
            "POST",
            "/api/settings",
            headers=csrf_hdr,
            body={"scope": "repo", "finops": {"auto_ingest_enabled": True, "auto_ingest_cooldown_minutes": 60}},
        )
        assert st_ok == 200
        assert data_ok["ok"] is True
        assert data_ok["settings"]["finops"] == {
            "auto_ingest_enabled": True,
            "auto_ingest_cooldown_minutes": 60,
        }
        assert data_ok["settings"]["finops_auto_ingest_enabled"] is True
        assert data_ok["settings"]["finops_auto_ingest_cooldown_minutes"] == 60

        st_get2, data_get2 = _dispatch(srv, "GET", "/api/settings")
        assert st_get2 == 200
        assert data_get2["finops_auto_ingest_enabled"] is True
        assert data_get2["finops_auto_ingest_cooldown_minutes"] == 60

        st_html2, html_res2 = _dispatch(srv, "GET", "/")
        assert st_html2 == 200
        assert '"finops_auto_ingest_enabled": true' in html_res2["raw"]
        assert '"finops_auto_ingest_cooldown_minutes": 60' in html_res2["raw"]

        # Partial update preserves cooldown
        st_partial, data_partial = _dispatch(
            srv,
            "POST",
            "/api/settings",
            headers=csrf_hdr,
            body={"scope": "repo", "finops": {"auto_ingest_enabled": False}},
        )
        assert st_partial == 200
        assert data_partial["settings"]["finops"] == {
            "auto_ingest_enabled": False,
            "auto_ingest_cooldown_minutes": 60,
        }

        # 5. GET /api/finops/leaderboard passes through cache_hit_ratio & cache_hit_pct cleanly
        mock_lb = {
            "version": 1,
            "generated_at": "2026-12-17T12:00:00Z",
            "filters": {"epic": None, "card": None, "include_private": True},
            "rows": [
                {
                    "tool": "claude",
                    "model": "claude-sonnet-4-5",
                    "model_family": "anthropic",
                    "verified_cards": 3,
                    "cost_per_verified_card_usd": 0.12,
                    "verified_cost_usd": 0.36,
                    "rework_cost_usd": 0.04,
                    "unattributed_cost_usd": 0.0,
                    "first_pass_verify_rate": 1.0,
                    "retry_loop_rate": 0.0,
                    "median_cycle_seconds": 45.0,
                    "has_cost_telemetry": True,
                    "cache_read_tokens": 8420,
                    "cache_write_tokens": 580,
                    "cache_denom_tokens": 10000,
                    "cache_hit_ratio": 0.842,
                    "cache_hit_pct": 84.2,
                    "cost_source_summary": {"primary": "explicit"},
                }
            ],
            "by_stage": [],
            "summary": {
                "total_verified_cards": 3,
                "verified_cost_usd": 0.36,
                "rework_cost_usd": 0.04,
                "unattributed_cost_usd": 0.0,
                "has_cost_telemetry": True,
                "first_pass_verify_rate": 1.0,
                "retry_loop_rate": 0.0,
                "median_cycle_seconds": 45.0,
                "cache_read_tokens": 8420,
                "cache_write_tokens": 580,
                "cache_denom_tokens": 10000,
                "cache_hit_ratio": 0.842,
                "cache_hit_pct": 84.2,
            },
            "pricing_status": {"cost_source": "explicit", "is_stale": False},
            "pricing_warnings": [],
        }
        monkeypatch.setattr(cns_finops, "compute_finops_leaderboard", lambda *a, **kw: mock_lb)
        st_lb, data_lb = _dispatch(srv, "GET", "/api/finops/leaderboard")
        assert st_lb == 200
        assert data_lb["summary"]["cache_hit_ratio"] == 0.842
        assert data_lb["summary"]["cache_hit_pct"] == 84.2
        assert data_lb["rows"][0]["cache_hit_ratio"] == 0.842
        assert data_lb["rows"][0]["cache_hit_pct"] == 84.2
    finally:
        srv.server_close()

    # 6. Read-only server blocks POST /api/settings with 405
    srv_ro = cns_site.create_live_server(repo, host="127.0.0.1", port=0, writable=False, epic_mod=epic)
    try:
        ro_hdr = {"X-SwarmCNS-CSRF": srv_ro.cns_csrf_token}
        st_ro, _ = _dispatch(
            srv_ro,
            "POST",
            "/api/settings",
            headers=ro_hdr,
            body={"scope": "repo", "finops": {"auto_ingest_enabled": True, "auto_ingest_cooldown_minutes": 15}},
        )
        assert st_ro == 405
    finally:
        srv_ro.server_close()


def test_finops_ui_14_locale_catalog_and_static_wiring() -> None:
    en_cat = json.loads((I18N_DIR / "en.json").read_text(encoding="utf-8"))
    for key in NEW_FINOPS_UI_I18N_KEYS:
        assert key in en_cat and en_cat[key].strip(), f"Missing {key} in en.json"

    for code in EXPECTED_LOCALES:
        cat = json.loads((I18N_DIR / f"{code}.json").read_text(encoding="utf-8"))
        for key in NEW_FINOPS_UI_I18N_KEYS:
            assert key in cat and cat[key].strip(), f"Missing {key} in {code}.json"
            assert sorted(PLACEHOLDER_RE.findall(cat[key])) == sorted(PLACEHOLDER_RE.findall(en_cat[key]))
            if code != "en" and key not in (
                "finops.col_cache_hit",
                "finops.kpi_cache_hit",
                "settings.finops_auto_ingest_cooldown_5",
                "settings.finops_auto_ingest_cooldown_30",
                "settings.finops_auto_ingest_cooldown_60",
                "settings.finops_auto_ingest_cooldown_180",
            ):
                # Short numeric unit abbreviations ("5 min") and "Cache Hit %" loanwords may match English in Latin locales
                assert cat[key] != en_cat[key], f"{code}.json[{key!r}] was not translated"

    html_text = (ASSETS_DIR / "index.html").read_text(encoding="utf-8")
    js_text = (ASSETS_DIR / "app.js").read_text(encoding="utf-8")
    for tok in (
        "settingsFinopsAutoIngestEnabled",
        "settingsFinopsAutoIngestCooldownPreset",
        "settingsFinopsAutoIngestCooldown",
        "settingsFinopsAutoIngestSaveBtn",
    ):
        assert tok in html_text, f"Missing {tok} in index.html"
        assert tok in js_text, f"Missing {tok} in app.js"

    for tok in (
        "finops.kpi_cache_hit",
        "finops.col_cache_hit",
        "maybeAutoIngestFinops",
        "getFinopsAutoIngestPolicy",
        "finops_auto_ingest_enabled",
    ):
        assert tok in js_text, f"Missing {tok} in app.js"


def test_finops_dashboard_ui_cache_hit_and_throttled_auto_ingest_in_node() -> None:
    node_script = r"""
const assert = require("assert");
const fs = require("fs");
const vm = require("vm");

function makeElement(tag) {
  const el = {
    tagName: String(tag || "div").toUpperCase(),
    id: "",
    className: "",
    children: [],
    style: {},
    dataset: {},
    attrs: {},
    listeners: {},
    hidden: false,
    disabled: false,
    checked: false,
    value: "",
    textContent: "",
    innerHTML: "",
    classList: {
      add(...cls) {
        const cur = new Set(String(el.className || "").split(/\s+/).filter(Boolean));
        cls.forEach((c) => cur.add(c));
        el.className = Array.from(cur).join(" ");
      },
      remove(...cls) {
        const cur = new Set(String(el.className || "").split(/\s+/).filter(Boolean));
        cls.forEach((c) => cur.delete(c));
        el.className = Array.from(cur).join(" ");
      },
      toggle(c, force) {
        const cur = new Set(String(el.className || "").split(/\s+/).filter(Boolean));
        const has = cur.has(c);
        const on = force === undefined ? !has : Boolean(force);
        if (on) cur.add(c); else cur.delete(c);
        el.className = Array.from(cur).join(" ");
        return on;
      },
      contains(c) {
        return String(el.className || "").split(/\s+/).filter(Boolean).includes(c);
      },
    },
    appendChild(child) {
      el.children.push(child);
      return child;
    },
    insertBefore(child) {
      el.children.push(child);
      return child;
    },
    removeChild(child) {
      el.children = el.children.filter((c) => c !== child);
      return child;
    },
    remove() {},
    focus() {},
    contains() { return false; },
    setAttribute(k, v) { el.attrs[k] = String(v); },
    removeAttribute(k) { delete el.attrs[k]; },
    getAttribute(k) { return Object.prototype.hasOwnProperty.call(el.attrs, k) ? el.attrs[k] : null; },
    addEventListener(ev, fn) { (el.listeners[ev] = el.listeners[ev] || []).push(fn); },
    dispatchEvent(evObj) {
      const ev = typeof evObj === "string" ? { type: evObj } : evObj;
      if (!ev.preventDefault) ev.preventDefault = () => {};
      (el.listeners[ev.type] || []).forEach((fn) => fn(ev));
    },
    click() { el.dispatchEvent({ type: "click" }); },
    querySelector(sel) {
      if (sel === ".toast-close-btn") return makeElement("button");
      return null;
    },
    querySelectorAll() { return []; },
  };
  return el;
}

function findNodes(root, pred, out = []) {
  if (!root || typeof root !== "object") return out;
  if (pred(root)) out.push(root);
  if (Array.isArray(root.children)) {
    for (const ch of root.children) findNodes(ch, pred, out);
  }
  return out;
}

function collectText(root) {
  if (!root || typeof root !== "object") return "";
  let s = root.textContent ? String(root.textContent) : "";
  if (Array.isArray(root.children)) {
    for (const ch of root.children) s += " " + collectText(ch);
  }
  return s;
}

const store = {};
const lsMock = {
  getItem(k) { return Object.prototype.hasOwnProperty.call(store, k) ? store[k] : null; },
  setItem(k, v) { store[k] = String(v); },
  removeItem(k) { delete store[k]; },
};

const localesMeta = JSON.parse(fs.readFileSync("framework/site_assets/i18n/locales.json", "utf8"));
const bundles = {};
for (const m of localesMeta) {
  bundles[m.code] = JSON.parse(fs.readFileSync(`framework/site_assets/i18n/${m.code}.json`, "utf8"));
}

const byIdBase = {};
[
  "panel-finops",
  "inspectorDialog",
  "inspectorBadges",
  "inspectorTitle",
  "inspectorBody",
  "toastHost",
].forEach((id) => {
  const el = makeElement("div");
  el.id = id;
  byIdBase[id] = el;
});
const byId = new Proxy(byIdBase, {
  get(target, prop) {
    if (typeof prop === "string" && !Object.prototype.hasOwnProperty.call(target, prop)) {
      const el = makeElement("div");
      el.id = prop;
      target[prop] = el;
    }
    return target[prop];
  },
});
byId.inspectorDialog.open = false;
byId.inspectorDialog.showModal = () => { byId.inspectorDialog.open = true; };
byId.inspectorDialog.close = () => { byId.inspectorDialog.open = false; };

const requests = [];
let mockSettings = {
  provider: "local",
  model: "cns-local",
  source: "repo",
  providers: [{ id: "local", label: "Local", requires_key: false, default_model: "cns-local" }],
  preflight: { mode: "light", block_on: "hard_only" },
  finops: { auto_ingest_enabled: false, auto_ingest_cooldown_minutes: 15 },
  finops_auto_ingest_enabled: false,
  finops_auto_ingest_cooldown_minutes: 15,
};
let mockIngestResponse = {
  ok: true,
  ingested_events: 2,
  files_scanned: 3,
  skipped_duplicates: 0,
  leaderboard: {
    ok: true,
    summary: {
      total_verified_cards: 4,
      verified_cost_usd: 0.42,
      rework_cost_usd: 0.05,
      unattributed_cost_usd: 0.0,
      first_pass_verify_rate: 1.0,
      retry_loop_rate: 0.0,
      median_cycle_seconds: 50,
      has_cost_telemetry: true,
      cache_hit_pct: 91.5,
      cache_hit_ratio: 0.915,
    },
    rows: [
      {
        tool: "claude",
        model: "claude-sonnet-4-5",
        verified_cards: 4,
        cost_per_verified_card_usd: 0.105,
        verified_cost_usd: 0.42,
        rework_cost_usd: 0.05,
        unattributed_cost_usd: 0.0,
        first_pass_verify_rate: 1.0,
        retry_loop_rate: 0.0,
        median_cycle_seconds: 50,
        has_cost_telemetry: true,
        cache_hit_pct: 91.5,
        cache_hit_ratio: 0.915,
        cost_source_summary: { primary: "explicit" },
      },
    ],
    by_stage: [],
    pricing_status: {},
  },
};

const fetchMock = async (url, opts) => {
  const method = (opts && opts.method) || "GET";
  const bodyObj = opts && opts.body ? JSON.parse(opts.body) : null;
  requests.push({ url, method, headers: (opts && opts.headers) || {}, bodyObj });
  if (url === "/api/settings" && method === "GET") {
    return { ok: true, status: 200, json: async () => mockSettings };
  }
  if (url === "/api/settings" && method === "POST") {
    mockSettings = {
      ...mockSettings,
      finops: bodyObj.finops,
      finops_auto_ingest_enabled: bodyObj.finops.auto_ingest_enabled,
      finops_auto_ingest_cooldown_minutes: bodyObj.finops.auto_ingest_cooldown_minutes,
    };
    return { ok: true, status: 200, json: async () => ({ ok: true, settings: mockSettings }) };
  }
  if (url.startsWith("/api/finops/ingest") && method === "POST") {
    return { ok: true, status: 200, json: async () => mockIngestResponse };
  }
  if (url.startsWith("/api/finops/leaderboard")) {
    return { ok: true, status: 200, json: async () => mockIngestResponse.leaderboard };
  }
  return { ok: true, status: 200, json: async () => ({ ok: true }) };
};

const runtimeObj = {
  live_api: "/api/snapshot.json",
  writable: true,
  csrf_token: "csrf-finops-ux",
  repo_id: "demo-repo",
  settings_api: "/api/settings",
  finops_leaderboard_api: "/api/finops/leaderboard",
  finops_ingest_api: "/api/finops/ingest",
  finops_auto_ingest_enabled: false,
  finops_auto_ingest_cooldown_minutes: 15,
};

const windowObj = {
  __EOS_SNAPSHOT__: {
    meta: { repo_id: "demo-repo", repo_name: "Demo", counts: { epics: 1, done: 0 } },
    epics: [{ id: "EPIC_001_TST", title: "Demo" }],
    items: [],
    streams: [],
    decisions: [],
  },
  __EOS_LIVE_API__: "/api/snapshot.json",
  __EOS_RUNTIME__: runtimeObj,
  __EOS_I18N_META__: localesMeta,
  __EOS_I18N_EN__: bundles.en,
  __EOS_I18N_BUNDLES__: bundles,
  location: { hash: "#finops", search: "", pathname: "/", href: "http://127.0.0.1:8765/" },
  history: { replaceState() {} },
  matchMedia: () => ({ matches: false, addEventListener() {} }),
  addEventListener() {},
  localStorage: lsMock,
  sessionStorage: lsMock,
  fetch: fetchMock,
};

const docObj = {
  body: makeElement("body"),
  activeElement: makeElement("body"),
  hidden: false,
  documentElement: { lang: "en-US", dir: "ltr", setAttribute() {} },
  title: "",
  getElementById(id) { return byId[id] || null; },
  querySelector() { return null; },
  querySelectorAll() { return []; },
  createElement(tag) { return makeElement(tag); },
  createTextNode(txt) { return { textContent: String(txt || "") }; },
  addEventListener() {},
};

const ctx = {
  module: { exports: {} },
  window: windowObj,
  document: docObj,
  navigator: { languages: ["en-US"], language: "en-US" },
  HTMLDialogElement: { prototype: { closedBy: "any" } },
  localStorage: lsMock,
  sessionStorage: lsMock,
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
const app = ctx.module.exports;

(async () => {
  // 1. Default OFF invariant: zero automatic calls to /api/finops/ingest
  assert.deepStrictEqual(JSON.parse(JSON.stringify(app.getFinopsAutoIngestPolicy())), { enabled: false, cooldown_minutes: 15 });
  const resOff = await app.maybeAutoIngestFinops({ nowMs: 1_000_000_000 });
  assert.strictEqual(resOff, false);
  app.renderFinops();
  await new Promise((r) => setTimeout(r, 20));
  assert.strictEqual(
    requests.filter((r) => r.url.includes("/api/finops/ingest")).length,
    0,
    "Default OFF must make ZERO automatic /api/finops/ingest calls"
  );

  // 2. Cache Hit % KPI & Column across all 14 locales (including RTL ar & he) + graceful fallbacks
  const host = makeElement("div");
  const lbPayload = {
    ok: true,
    summary: {
      total_verified_cards: 3,
      verified_cost_usd: 0.36,
      rework_cost_usd: 0.04,
      unattributed_cost_usd: 0.0,
      first_pass_verify_rate: 1.0,
      retry_loop_rate: 0.0,
      median_cycle_seconds: 45,
      has_cost_telemetry: true,
      cache_hit_pct: 84.2,
      cache_hit_ratio: 0.842,
    },
    rows: [
      {
        tool: "claude",
        model: "claude-sonnet-4-5",
        verified_cards: 2,
        cost_per_verified_card_usd: 0.15,
        verified_cost_usd: 0.3,
        rework_cost_usd: 0.04,
        unattributed_cost_usd: 0.0,
        first_pass_verify_rate: 1.0,
        retry_loop_rate: 0.0,
        median_cycle_seconds: 45,
        has_cost_telemetry: true,
        cache_hit_pct: 84.2,
        cache_hit_ratio: 0.842,
        cost_source_summary: { primary: "explicit" },
      },
      {
        tool: "codex",
        model: "gpt-5.3",
        verified_cards: 1,
        cost_per_verified_card_usd: 0.06,
        verified_cost_usd: 0.06,
        rework_cost_usd: 0.0,
        unattributed_cost_usd: 0.0,
        first_pass_verify_rate: 1.0,
        retry_loop_rate: 0.0,
        median_cycle_seconds: 30,
        has_cost_telemetry: true,
        cache_hit_pct: null,
        cache_hit_ratio: 0.75,
        cost_source_summary: { primary: "estimated_fallback" },
      },
      {
        tool: "devin",
        model: "devin-cloud",
        verified_cards: 1,
        cost_per_verified_card_usd: 0.1,
        verified_cost_usd: 0.1,
        rework_cost_usd: 0.0,
        unattributed_cost_usd: 0.0,
        first_pass_verify_rate: 1.0,
        retry_loop_rate: 0.0,
        median_cycle_seconds: 60,
        has_cost_telemetry: true,
        cache_hit_pct: null,
        cache_hit_ratio: null,
        cost_source_summary: { primary: "explicit" },
      },
    ],
    by_stage: [],
    pricing_status: {},
  };

  for (const m of localesMeta) {
    await app.setLocale(m.code);
    assert.strictEqual(docObj.documentElement.dir, m.direction);
    app.renderFinopsLeaderboardDom(host, lbPayload, { onRefresh() {}, onCopyShare() {} });
    assert.strictEqual(findNodes(host, (n) => Boolean(n.innerHTML)).length, 0);
    const txt = collectText(host);
    assert(txt.includes(bundles[m.code]["finops.kpi_cache_hit"]), `Missing KPI label in ${m.code}`);
    assert(txt.includes(bundles[m.code]["finops.col_cache_hit"]), `Missing column label in ${m.code}`);
    assert(txt.includes("84.2%"));
    assert(txt.includes("75.0%"));
    assert(txt.includes("—"));
    const ltrNums = findNodes(host, (n) => n.classList && n.classList.contains("finops-num-ltr") && n.getAttribute("dir") === "ltr");
    assert(ltrNums.length >= 4, `Expected RTL-safe dir=ltr numeric spans in ${m.code}`);
  }
  await app.setLocale("en");

  // Markdown export includes Cache Hit %
  app.state.finopsData = lbPayload;
  const mdOut = app.buildTabExportMarkdown(app.buildTabExportPayload("finops"));
  assert(mdOut.includes("Cache Hit %"));
  assert(mdOut.includes("84.2%"));

  // 3. Settings UI rendering, validation, save & read-only gating
  const settingsHost = makeElement("div");
  app.renderFinopsAutoIngestSettingsSection(settingsHost);
  const chk = findNodes(settingsHost, (n) => n.id === "settingsFinopsAutoIngestEnabled")[0];
  const preset = findNodes(settingsHost, (n) => n.id === "settingsFinopsAutoIngestCooldownPreset")[0];
  const numIn = findNodes(settingsHost, (n) => n.id === "settingsFinopsAutoIngestCooldown")[0];
  const statusEl = findNodes(settingsHost, (n) => n.id === "settingsFinopsAutoIngestStatus")[0];
  const saveBtn = findNodes(settingsHost, (n) => n.id === "settingsFinopsAutoIngestSaveBtn")[0];
  assert.strictEqual(chk.checked, false);
  assert.strictEqual(preset.value, "15");
  assert.strictEqual(numIn.value, "15");
  assert.strictEqual(chk.disabled, false);

  // Client-side bounds guard rejects <5 or >1440 without firing POST
  const preReqCount = requests.length;
  const badSave = await app.saveFinopsAutoIngestSettingsRequest(true, "3", statusEl, saveBtn);
  assert.strictEqual(badSave, null);
  assert.strictEqual(requests.length, preReqCount);

  // Valid save updates chatSettings & RUNTIME
  const okSave = await app.saveFinopsAutoIngestSettingsRequest(true, "30", statusEl, saveBtn);
  assert.ok(okSave && okSave.ok);
  const postSettings = requests.find((r) => r.url === "/api/settings" && r.method === "POST");
  assert.ok(postSettings);
  assert.strictEqual(postSettings.headers["X-SwarmCNS-CSRF"], "csrf-finops-ux");
  assert.deepStrictEqual(JSON.parse(JSON.stringify(postSettings.bodyObj)), {
    scope: "repo",
    finops: { auto_ingest_enabled: true, auto_ingest_cooldown_minutes: 30 },
  });
  assert.deepStrictEqual(JSON.parse(JSON.stringify(app.getFinopsAutoIngestPolicy())), { enabled: true, cooldown_minutes: 30 });

  // Read-only disables controls
  runtimeObj.writable = false;
  const roHost = makeElement("div");
  app.renderFinopsAutoIngestSettingsSection(roHost);
  assert.strictEqual(findNodes(roHost, (n) => n.id === "settingsFinopsAutoIngestEnabled")[0].disabled, true);
  assert.strictEqual(findNodes(roHost, (n) => n.id === "settingsFinopsAutoIngestCooldown")[0].disabled, true);
  assert.strictEqual(findNodes(roHost, (n) => n.id === "settingsFinopsAutoIngestSaveBtn")[0].disabled, true);
  assert.strictEqual(await app.maybeAutoIngestFinops({ nowMs: 2_000_000_000 }), false);
  runtimeObj.writable = true;

  // 4. Throttled auto-ingest trigger: in-flight guard, cooldown window, repo query param, silent refresh
  app.state.tab = "finops";
  app.state.finopsIngesting = true;
  assert.strictEqual(await app.maybeAutoIngestFinops({ nowMs: 2_000_000_000 }), false);
  app.state.finopsIngesting = false;

  const t0 = 2_000_000_000;
  const didRun1 = await app.maybeAutoIngestFinops({ nowMs: t0 });
  assert.strictEqual(didRun1, true);
  const ingReqs1 = requests.filter((r) => r.url.includes("/api/finops/ingest"));
  assert.strictEqual(ingReqs1.length, 1);
  assert.strictEqual(ingReqs1[0].url, "/api/finops/ingest?repo=demo-repo");
  assert.strictEqual(ingReqs1[0].headers["X-SwarmCNS-CSRF"], "csrf-finops-ux");
  assert.strictEqual(app.state.finopsData.summary.cache_hit_pct, 91.5);

  // Within 30-min cooldown (t0 + 10 min) -> must NOT fire again
  assert.strictEqual(await app.maybeAutoIngestFinops({ nowMs: t0 + 10 * 60 * 1000 }), false);
  assert.strictEqual(requests.filter((r) => r.url.includes("/api/finops/ingest")).length, 1);

  // After 30-min cooldown (t0 + 31 min) -> fires once more
  assert.strictEqual(await app.maybeAutoIngestFinops({ nowMs: t0 + 31 * 60 * 1000 }), true);
  assert.strictEqual(requests.filter((r) => r.url.includes("/api/finops/ingest")).length, 2);

  console.log("NODE_FINOPS_UX_OK");
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
"""
    out = _run_node(node_script)
    assert "NODE_FINOPS_UX_OK" in out


def test_local_assistant_answers_v251_finops_opencode_and_site_service(tmp_path: Path) -> None:
    repo = _init_test_repo(tmp_path / "assistant_v251")
    snap = streams.collect_repo_snapshot(repo, epic_mod=epic)

    res_oc = cns_control.handle_chat_message(
        repo,
        snap,
        "How do OpenCode hooks and cns.ts work?",
        writable=False,
    )
    assert res_oc["provider"] == "local"
    assert "plugins/opencode-swarmcns/cns.ts" in res_oc["reply"]
    assert "tool.execute.before" in res_oc["reply"]
    assert "experimental.chat.system.transform" in res_oc["reply"]

    res_fn = cns_control.handle_chat_message(
        repo,
        snap,
        "How do FinOps Cache Hit % and Auto-Import IDE Costs work?",
        writable=False,
    )
    assert res_fn["provider"] == "local"
    assert "cache_hit_pct" in res_fn["reply"]
    assert "auto_ingest_enabled" in res_fn["reply"]
    assert "POST /api/finops/ingest" in res_fn["reply"]

    res_svc = cns_control.handle_chat_message(
        repo,
        snap,
        "How do I manage the Dashboard daemon with cns site service?",
        writable=False,
    )
    assert res_svc["provider"] == "local"
    assert "cns site service install|uninstall|status|restart" in res_svc["reply"]
    assert "launchd" in res_svc["reply"]
    assert "systemd --user" in res_svc["reply"]
